"""Local setup and server entry point. Docker uses the production WSGI server."""
import argparse
import getpass
import os
import secrets
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from app import accounts, clinical
from app.db import database, directory, ident, migrate, now
from app.http import application


def demo():
    if os.getenv("APP_ENV")=="production":
        raise SystemExit("Local demo accounts are disabled in production.")
    credentials=directory() / "demo-logins.txt"
    with database() as db:
        if db.one("SELECT id FROM users LIMIT 1"):
            print("Existing database preserved. Demo logins, if created here, are in", credentials)
            return
        lines=[]
        users={}
        for role,name in (("admin","Asha Rao"),("doctor","Dr Mira Sen"),("staff","Nila Das"),("patient","Avery Demo")):
            password=secrets.token_urlsafe(18)
            email=role+"@medikiosk.test"
            users[role]=accounts.add_user(db,dict(name=name,email=email,password=password),role)
            lines.append(f"{role:8} {email:25} {password}")
        for i,name in enumerate(("Avery Demo","Robin Sample","Morgan Example")):
            pid=ident("MK")
            db.execute("INSERT INTO patients VALUES (?,?,?,?,?,?,?)",
                       (pid,name,"1998-05-12","",users["patient"] if i==0 else None,users["doctor"],now()))
            clinical.insert_visit(db,pid,{"symptoms":["Fatigue reported for three days.","Follow-up visit.","Reports a mild headache."][i],
                                       "history":"Synthetic intake for demonstration."})
            db.log(users["staff"],"patient.registered",pid)
        with open(credentials,"x",encoding="utf-8") as out:
            out.write("\n".join(lines)+"\n")
        try:
            credentials.chmod(0o600)
        except OSError:
            pass
    print("Local demo ready. Open",credentials,"for your four generated credentials.")


def bootstrap():
    email=os.getenv("ADMIN_EMAIL","")
    password=os.getenv("ADMIN_PASSWORD","")
    if email and password:
        with database() as db:
            if not db.one("SELECT id FROM users WHERE role='admin' LIMIT 1"):
                accounts.add_user(db,dict(email=email,password=password,name="Workspace administrator"),"admin")


class LocalServer(ThreadingMixIn,WSGIServer):
    daemon_threads=True


class QuietHandler(WSGIRequestHandler):
    def log_message(self,format,*args):
        pass


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["demo","migrate","create-admin","serve"])
    parser.add_argument("--port",type=int,default=int(os.getenv("PORT","8765")))
    args=parser.parse_args()
    migrate()
    if args.command=="demo":
        demo()
    elif args.command=="create-admin":
        with database() as db:
            accounts.add_user(db,{"name":input("Display name: "),"email":input("Email: "),
                                  "password":getpass.getpass("Password (12+ characters): ")},"admin")
    elif args.command=="serve":
        bootstrap()
        if os.getenv("APP_ENV")=="production":
            from waitress import serve
            serve(application,host="0.0.0.0",port=args.port,threads=4,max_request_body_size=7*1024*1024,
                  expose_tracebacks=False,channel_timeout=90)
        else:
            print(f"MediKiosk is running at http://127.0.0.1:{args.port}",flush=True)
            with make_server("127.0.0.1",args.port,application,server_class=LocalServer,handler_class=QuietHandler) as server:
                server.serve_forever()


if __name__=="__main__":
    main()

