import hashlib
import hmac
import os
import re
import secrets
import time

from .db import ident, now
from .http import Problem, check, digest, field, route


def encode(password, salt=None):
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=3, maxmem=64*1024**2)
    return salt + ":" + key.hex()


def add_user(db, data, role):
    email = field(data, "email", 254).lower()
    check(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email), 422, "Enter a valid email address.")
    password = data.get("password")
    check(isinstance(password, str) and 12 <= len(password) <= 128, 422, "Use a password with 12–128 characters.")
    uid = ident("U")
    db.execute("INSERT INTO users VALUES (?,?,?,?,?,1,?)",
               (uid,email,field(data,"name",80),encode(password),role,now()))
    if role == "doctor":
        db.execute("INSERT INTO doctors VALUES (?)", (uid,))
    return uid


def cookie(token, age):
    secure = "; Secure" if os.getenv("APP_ENV") == "production" else ""
    return ("Set-Cookie", f"mk_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={age}{secure}")


def throttle(req, namespace, value, maximum):
    current = int(time.time())
    db = req.db
    db.execute("DELETE FROM login_limits WHERE expires<=?", (current,))
    key = digest(namespace + value)
    db.execute("INSERT INTO login_limits VALUES (?,1,?) ON CONFLICT(bucket) "
               "DO UPDATE SET attempts=login_limits.attempts+1", (key,current+600))
    return db.one("SELECT attempts FROM login_limits WHERE bucket=?", (key,))["attempts"] <= maximum


@route("POST","/api/login",public=True)
def login(req):
    data = req.json()
    email = field(data,"email",254).lower()
    password = data.get("password")
    check(isinstance(password,str) and len(password)<=128,422,"Invalid password.")
    if not throttle(req,"login:",email,15) or not throttle(req,"ip:",req.env.get("REMOTE_ADDR",""),120):
        return Problem(429,"Too many attempts. Try again in ten minutes.")
    user = req.db.one("SELECT * FROM users WHERE email=? AND active=1", (email,))
    salt = user["password_hash"].split(":")[0] if user else "0"*32
    actual = encode(password,salt)
    if not user or not hmac.compare_digest(actual,user["password_hash"]):
        return Problem(401,"The email or password is incorrect.")
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    current = int(time.time())
    req.db.execute("DELETE FROM sessions WHERE expires<=? OR token_hash=?", (current,digest(req.token)))
    req.db.execute("INSERT INTO sessions VALUES (?,?,?,?)",(digest(token),user["id"],csrf,current+28800))
    req.headers.append(cookie(token,28800))
    req.db.log(user["id"],"login",user["id"])
    return {k:user[k] for k in ("id","name","role","email")} | {"csrf":csrf}


@route("POST","/api/logout")
def logout(req):
    req.db.execute("DELETE FROM sessions WHERE token_hash=?", (digest(req.token),))
    req.headers.append(cookie("",0))
    return {"ok":True}


@route("GET","/api/me")
def me(req):
    return req.user


@route("GET","/health",public=True)
def health(req):
    req.db.one("SELECT name FROM migrations LIMIT 1")
    return {"status":"ok"}


@route("GET","/api/doctors",public=True)
def doctors(req):
    return req.db.all("SELECT id,name FROM users WHERE role='doctor' AND active=1 ORDER BY name")


@route("GET","/api/admin",capability="accounts")
def admin(req):
    db = req.db
    return {
        "users":db.all("SELECT id,name,email,role,active FROM users WHERE role!='patient' ORDER BY name"),
        "roles":db.all("SELECT * FROM permissions ORDER BY role,capability"),
        "stats":{table:db.one("SELECT COUNT(*) AS n FROM "+table)["n"] for table in ("patients","documents","approvals")},
        "processing":db.all("SELECT status,COUNT(*) AS n FROM ocr_results GROUP BY status"),
        "audit":db.all("SELECT a.created,a.action,a.target,u.name AS actor FROM audit a LEFT JOIN users u ON u.id=a.actor ORDER BY a.created DESC LIMIT 150"),
        "patients":db.all("SELECT id,created FROM patients ORDER BY created DESC LIMIT 200")
    }


@route("POST","/api/admin/users",capability="accounts")
def create_staff(req):
    data = req.json()
    role = field(data,"role")
    check(role in ("doctor","staff","admin"),422,"Select a hospital role.")
    uid = add_user(req.db,data,role)
    req.log("account.created",uid)
    return {"id":uid}


@route("PATCH","/api/admin/users/<uid>",capability="accounts")
def change_staff(req,uid):
    data = req.json()
    user = req.db.one("SELECT role FROM users WHERE id=?", (uid,))
    check(user and user["role"]!="patient" and uid!=req.user["id"],409,"Select another hospital account.")
    active,role = data.get("active"),data.get("role")
    check(type(active) is bool and role in ("doctor","staff","admin"),422,"Invalid account settings.")
    if user["role"]=="doctor" and (not active or role!="doctor"):
        check(not req.db.one("SELECT id FROM patients WHERE doctor=? LIMIT 1",(uid,)),409,"Reassign this doctor's patients first.")
    if role=="doctor":
        req.db.execute("INSERT INTO doctors VALUES (?) ON CONFLICT(user_id) DO NOTHING",(uid,))
    req.db.execute("UPDATE users SET role=?,active=? WHERE id=?",(role,int(active),uid))
    req.db.execute("DELETE FROM sessions WHERE user_id=?",(uid,))
    req.log("account.updated",uid)
    return {"ok":True}

