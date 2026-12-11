"""Small same-origin WSGI router. Every non-public route requires a session."""
import hashlib
import hmac
import json
import os
import re
import sqlite3
import time
import traceback
from http import HTTPStatus
from http.cookies import SimpleCookie
from urllib.parse import parse_qs

from .db import ROOT, database

routes = []
MAX_BYTES = 6 * 1024 * 1024


class Problem(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def check(value, status, message):
    if not value:
        raise Problem(status, message)


def field(data, key, limit=200, required=True):
    val = data.get(key, "")
    check(isinstance(val, str), 422, f"Invalid {key}.")
    val = val.strip()
    check(len(val) <= limit and (val or not required) and "\x00" not in val, 422,
          f"Enter a valid {key.replace('_',' ')} (up to {limit} characters).")
    return val


def route(method, path, *, public=False, capability=None):
    def register(fn):
        pattern = re.sub(r"<(\w+)>", r"(?P<\1>[A-Za-z0-9-]+)", path)
        routes.append((method, re.compile(pattern), public, capability, fn))
        return fn
    return register


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Request:
    def __init__(self, env, db):
        self.env = env
        self.db = db
        self.headers = []
        self.user = None
        self.query = {k: v[0] for k, v in parse_qs(env["QUERY_STRING"]).items()}
        self.method = env["REQUEST_METHOD"]
        self.token = ""
        cookie = SimpleCookie()
        cookie.load(env.get("HTTP_COOKIE", ""))
        if "mk_session" in cookie:
            self.token = cookie["mk_session"].value

    def auth(self, capability):
        self.user = self.db.one(
            "SELECT u.id,u.name,u.email,u.role,s.csrf FROM sessions s JOIN users u ON s.user_id=u.id "
            "WHERE s.token_hash=? AND s.expires>? AND u.active=1", (digest(self.token), int(time.time())))
        check(self.user, 401, "Sign in to continue.")
        if self.method != "GET":
            check(hmac.compare_digest(self.env.get("HTTP_X_CSRF_TOKEN", ""), self.user["csrf"]),
                  403, "Refresh the page before trying again.")
        if capability:
            check(self.db.one("SELECT 1 FROM permissions WHERE role=? AND capability=?",
                              (self.user["role"], capability)), 403, "Your role cannot perform this action.")

    def read(self, limit):
        try:
            size = int(self.env.get("CONTENT_LENGTH") or 0)
        except ValueError:
            raise Problem(400, "Invalid content length.")
        check(0 < size <= limit, 413, "Empty request or file exceeds the size limit.")
        return self.env["wsgi.input"].read(size)

    def json(self):
        check(self.env.get("CONTENT_TYPE","").split(";")[0] == "application/json", 415, "Use JSON.")
        try:
            data = json.loads(self.read(256 * 1024))
        except (ValueError, UnicodeError, RecursionError):
            raise Problem(400, "Invalid JSON.")
        check(isinstance(data, dict), 422, "A JSON object is required.")
        return data

    def log(self, action, target):
        self.db.log(self.user["id"] if self.user else None, action, target)


class FileResponse:
    def __init__(self, data, mime, name=None):
        self.data, self.mime, self.name = data, mime, name


STATIC = {"/": ("index.html","text/html"), "/app.js": ("app.js","text/javascript"),
          "/style.css": ("style.css","text/css"), "/mark.svg": ("mark.svg","image/svg+xml")}


def application(env, start):
    path = env["PATH_INFO"]
    status, extra = 200, []
    try:
        if path in STATIC and env["REQUEST_METHOD"] == "GET":
            name, mime = STATIC[path]
            result = FileResponse((ROOT / "web" / name).read_bytes(), mime)
        else:
            with database() as db:
                req = Request(env, db)
                for method, regex, public, capability, fn in routes:
                    match = regex.fullmatch(path)
                    if match and method == req.method:
                        if not public:
                            req.auth(capability)
                        result = fn(req, **match.groupdict())
                        extra = req.headers
                        if isinstance(result, Problem):
                            status, result = result.status, {"error": str(result)}
                        break
                else:
                    raise Problem(404, "Resource unavailable.")
    except Problem as err:
        status, result = err.status, {"error": str(err)}
    except Exception as err:
        if isinstance(err, sqlite3.IntegrityError) or getattr(err, "sqlstate", "") == "23505":
            status, result = 409, {"error": "This entry conflicts with an existing record."}
        else:
            # Log code locations and exception class only. Clinical content stays out of logs.
            print(type(err).__name__, [(f.name,f.lineno) for f in traceback.extract_tb(err.__traceback__)], flush=True)
            status, result = 500, {"error": "Request failed. Contact the workspace administrator."}
    if isinstance(result, FileResponse):
        data, mime = result.data, result.mime
        if result.name:
            extra.append(("Content-Disposition", 'attachment; filename="' + result.name + '"'))
    else:
        data, mime = json.dumps(result, ensure_ascii=False).encode(), "application/json"
    extra += [("Content-Type", mime), ("Content-Length", str(len(data))), ("Cache-Control","no-store"),
              ("X-Content-Type-Options","nosniff"), ("Referrer-Policy","no-referrer"),
              ("Content-Security-Policy","default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")]
    if os.getenv("APP_ENV") == "production":
        extra.append(("Strict-Transport-Security","max-age=31536000"))
    start(f"{status} {HTTPStatus(status).phrase}", extra)
    return [data]

