import json
from datetime import date
from pathlib import PurePath

from .accounts import add_user, throttle
from .db import ident, now
from .export import render
from .http import FileResponse, MAX_BYTES, Problem, check, field, route
from .ocr import extract
from .summary import INTAKE, LABELS, generate


def scope(req):
    role = req.user["role"]
    if role == "staff":
        return "1=1",()
    if role == "doctor":
        return "p.doctor=?",(req.user["id"],)
    if role == "patient":
        return "p.owner=?",(req.user["id"],)
    raise Problem(403,"Clinical records require a clinical role.")


def patient(req,pid):
    clause,args = scope(req)
    p=req.db.one("SELECT p.*,u.name AS doctor_name FROM patients p JOIN users u ON p.doctor=u.id "
                 "WHERE p.id=? AND "+clause,(pid,*args))
    check(p,404,"Patient unavailable.")
    return p


def visit(req,rid):
    r=req.db.one("SELECT * FROM records WHERE id=?",(rid,))
    check(r,404,"Visit unavailable.")
    return r,patient(req,r["patient"])


def touch(db,rid):
    db.execute("UPDATE records SET revision=revision+1 WHERE id=?",(rid,))


def intake(data):
    values={key:field(data,key,1500,required=(key=="symptoms")) for key in INTAKE}
    return json.dumps(values,ensure_ascii=False)


def insert_visit(db,pid,data):
    rid=ident("V")
    db.execute("INSERT INTO records VALUES (?,?,?,1,?)",(rid,pid,intake(data),now()))
    return rid


def insert_patient(req,data,owner=None):
    doc=field(data,"doctor")
    check(req.db.one("SELECT id FROM users WHERE id=? AND active=1 AND role='doctor'",(doc,)),
          422,"Choose an available doctor.")
    dob=field(data,"dob",10)
    try:
        birth=date.fromisoformat(dob)
    except ValueError:
        raise Problem(422,"Enter a valid date of birth.")
    check(date(1900,1,1)<=birth<=date.today(),422,"Date of birth is outside the accepted range.")
    pid=ident("MK")
    req.db.execute("INSERT INTO patients VALUES (?,?,?,?,?,?,?)",
                   (pid,field(data,"name",80),dob,field(data,"contact",80,False),owner,doc,now()))
    rid=insert_visit(req.db,pid,data)
    req.db.log(owner or req.user["id"],"patient.registered",pid)
    return {"id":pid,"record":rid}


@route("POST","/api/register",public=True)
def register(req):
    data=req.json()
    if not throttle(req,"register:",req.env.get("REMOTE_ADDR",""),20):
        return Problem(429,"Too many registrations. Try again later.")
    uid=add_user(req.db,data,"patient")
    return insert_patient(req,data,uid)


@route("POST","/api/patients",capability="intake")
def create_patient(req):
    return insert_patient(req,req.json())


@route("GET","/api/patients",capability="clinical")
def patients(req):
    clause,args=scope(req)
    q=req.query.get("q","")[:100].lower().replace("!","!!").replace("%","!%").replace("_","!_")
    doctor=req.query.get("doctor","")[:100]
    return req.db.all("SELECT p.id,p.name,p.dob,p.created,u.name AS doctor_name,"
                      "(SELECT COUNT(*) FROM records r WHERE r.patient=p.id) AS visits "
                      "FROM patients p JOIN users u ON p.doctor=u.id WHERE "+clause+
                      " AND (LOWER(p.name) LIKE ? ESCAPE '!' OR LOWER(p.id) LIKE ? ESCAPE '!') "
                      "AND (?='' OR p.doctor=?) ORDER BY p.created DESC LIMIT 200",
                      (*args,"%"+q+"%","%"+q+"%",doctor,doctor))


@route("GET","/api/patients/<pid>",capability="clinical")
def detail(req,pid):
    p=patient(req,pid)
    req.log("patient.viewed",pid)
    records=req.db.all("SELECT * FROM records WHERE patient=? ORDER BY created DESC",(pid,))
    for r in records:
        r["intake"]=json.loads(r["intake"])
        r["documents"]=req.db.all("SELECT d.id,d.filename,d.mime,d.kind,o.status,o.engine,o.raw_text,o.verified_text "
                                  "FROM documents d JOIN ocr_results o ON o.document=d.id WHERE d.record=? ORDER BY d.created",(r["id"],))
        sql=("SELECT s.id,s.record,s.source_revision,s.version,s.engine,s.body,s.created,a.approved,u.name AS doctor_name "
             "FROM summaries s LEFT JOIN approvals a ON a.summary=s.id LEFT JOIN users u ON u.id=a.doctor WHERE s.record=?")
        if req.user["role"]!="doctor":
            sql+=" AND a.summary IS NOT NULL"
        r["summaries"]=req.db.all(sql+" ORDER BY s.created DESC",(r["id"],))
        for s in r["summaries"]:
            s["body"]=json.loads(s["body"])
    p.pop("owner",None)
    return {"patient":p,"records":records,"labels":LABELS}


@route("POST","/api/patients/<pid>/visits",capability="clinical")
def new_visit(req,pid):
    patient(req,pid)
    rid=insert_visit(req.db,pid,req.json())
    req.log("visit.created",rid)
    return {"id":rid}


@route("PATCH","/api/admin/patients/<pid>",capability="accounts")
def reassign(req,pid):
    doc=field(req.json(),"doctor")
    check(req.db.one("SELECT id FROM users WHERE id=? AND role='doctor' AND active=1",(doc,)),422,"Doctor unavailable.")
    check(req.db.execute("UPDATE patients SET doctor=? WHERE id=?",(doc,pid)).rowcount,404,"Patient unavailable.")
    req.log("patient.reassigned",pid)
    return {"ok":True}


@route("DELETE","/api/admin/patients/<pid>",capability="delete")
def delete_patient(req,pid):
    check(field(req.json(),"confirm")==pid,422,"Enter the complete patient ID to confirm deletion.")
    p=req.db.one("SELECT owner FROM patients WHERE id=?",(pid,))
    check(p,404,"Patient unavailable.")
    req.db.execute("DELETE FROM patients WHERE id=?",(pid,))
    if p["owner"]:
        req.db.execute("UPDATE users SET active=0,name='Deleted patient',email=?,password_hash='' WHERE id=?",
                       (ident("deleted")+"@invalid.local",p["owner"]))
        req.db.execute("DELETE FROM sessions WHERE user_id=?",(p["owner"],))
    req.log("patient.deleted",pid)
    return {"ok":True}


@route("POST","/api/visits/<rid>/documents",capability="clinical")
def upload(req,rid):
    visit(req,rid)
    name=field(req.query,"filename",100)
    check("/" not in name and "\\" not in name and all(ord(c)>=32 for c in name),422,"Invalid file name.")
    kind=field(req.query,"kind")
    check(kind in ("Lab report","Prescription","Discharge summary","Other"),422,"Choose a document type.")
    mime=req.env.get("CONTENT_TYPE","").split(";")[0]
    ext=PurePath(name).suffix.lower()
    check({".pdf":"application/pdf",".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png"}.get(ext)==mime,
          415,"Filename and document type must match.")
    content=req.read(MAX_BYTES)
    result=extract(content,mime)
    did=ident("D")
    req.db.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?)",(did,rid,name,kind,mime,content,now()))
    req.db.execute("INSERT INTO ocr_results VALUES (?,?,NULL,?,?,NULL)",
                   (did,result["text"],result["engine"],result["status"]))
    touch(req.db,rid)
    req.log("document.uploaded",did)
    return {"id":did,"status":result["status"],"engine":result["engine"]}


def document(req,did):
    doc=req.db.one("SELECT id,record,mime,filename FROM documents WHERE id=?",(did,))
    check(doc,404,"Document unavailable.")
    visit(req,doc["record"])
    return doc


@route("GET","/api/documents/<did>/file",capability="clinical")
def original(req,did):
    doc=document(req,did)
    content=req.db.one("SELECT content FROM documents WHERE id=?",(did,))["content"]
    req.log("document.downloaded",did)
    return FileResponse(bytes(content),doc["mime"],did+PurePath(doc["filename"]).suffix.lower())


@route("POST","/api/documents/<did>/verify",capability="clinical")
def verify(req,did):
    check(req.user["role"] in ("doctor","staff"),403,"Clinical staff must verify the transcription.")
    doc=document(req,did)
    data=req.json()
    text=field(data,"text",32000)
    check(type(data.get("revision")) is int,422,"Reload the current visit.")
    changed=req.db.execute("UPDATE records SET revision=revision+1 WHERE id=? AND revision=?",
                           (doc["record"],data["revision"])).rowcount
    check(changed,409,"The visit changed. Reload before verifying.")
    req.db.execute("UPDATE ocr_results SET verified_text=?,status='verified',reviewer=? WHERE document=?",
                   (text,req.user["id"],did))
    req.log("ocr.verified",did)
    return {"ok":True}


@route("POST","/api/visits/<rid>/summaries",capability="review")
def draft(req,rid):
    r,p=visit(req,rid)
    docs=req.db.all("SELECT d.id,d.filename,o.verified_text,o.status FROM documents d JOIN ocr_results o "
                    "ON o.document=d.id WHERE d.record=? ORDER BY d.created",(rid,))
    check(all(d["status"]=="verified" for d in docs),409,"Verify all document transcriptions before generating a draft.")
    body,engine=generate(p,json.loads(r["intake"]),docs)
    sid=ident("S")
    req.db.execute("INSERT INTO summaries VALUES (?,?,?,?,?,?,1,?)",
                   (sid,rid,r["revision"],json.dumps(body),engine,req.user["id"],now()))
    req.log("summary.generated",sid)
    return {"id":sid}


def summary(req,sid):
    s=req.db.one("SELECT s.*,a.approved,u.name AS doctor_name FROM summaries s "
                 "LEFT JOIN approvals a ON a.summary=s.id LEFT JOIN users u ON u.id=a.doctor WHERE s.id=?",(sid,))
    check(s,404,"Summary unavailable.")
    r,p=visit(req,s["record"])
    return s,r,p


@route("POST","/api/summaries/<sid>/review",capability="review")
def review(req,sid):
    s,r,_=summary(req,sid)
    data=req.json()
    check(not s["approved"],409,"An approved summary is immutable.")
    check(type(data.get("version")) is int and type(data.get("approve")) is bool,422,"Invalid review.")
    check(req.db.execute("UPDATE records SET revision=revision WHERE id=? AND revision=?",
                         (r["id"],s["source_revision"])).rowcount,409,"The source changed. Generate a fresh draft.")
    body=json.loads(s["body"])
    edits=data.get("edits",{})
    check(isinstance(edits,dict) and all(k in LABELS for k in edits),422,"Invalid section edits.")
    for key in edits:
        edited=field(edits,key,12000,False)
        if edited!="\n".join(row["text"] for row in body["sections"][key]):
            body["sections"][key]=[{"text":edited,"source":"Edited by "+req.user["name"]}] if edited else []
    body["doctor_note"]=field(data,"doctor_note",5000,False)
    changed=req.db.execute("UPDATE summaries SET body=?,version=version+1 WHERE id=? AND version=? "
                           "AND NOT EXISTS(SELECT 1 FROM approvals WHERE summary=?)",
                           (json.dumps(body),sid,data["version"],sid)).rowcount
    check(changed,409,"This draft was changed. Refresh before reviewing.")
    if data["approve"]:
        req.db.execute("INSERT INTO approvals VALUES (?,?,?)",(sid,req.user["id"],now()))
    req.log("summary.approved" if data["approve"] else "summary.edited",sid)
    return {"ok":True}


@route("GET","/api/summaries/<sid>/pdf",capability="clinical")
def pdf(req,sid):
    s,_,p=summary(req,sid)
    check(s["approved"],409,"Only approved summaries can be exported.")
    req.log("summary.exported",sid)
    return FileResponse(render(p,s,json.loads(s["body"])),"application/pdf",sid+".pdf")

