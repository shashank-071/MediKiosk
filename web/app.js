"use strict";
const app = document.querySelector("#app");
const modal = document.querySelector("#modal");
const feedback = document.querySelector("#feedback");
const state = {me:null, doctors:[], patients:[], detail:null, record:null, admin:null, page:"patients"};
const titles = {patients:"Patient register",register:"Register patient",accounts:"Staff accounts",activity:"System activity",retention:"Patient records"};
const intakeLabels = {symptoms:"Reported symptoms",history:"Medical history",conditions:"Existing conditions",medications:"Current medications",allergies:"Known allergies"};
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const date = iso => new Date(iso).toLocaleDateString("en-GB",{day:"2-digit",month:"short",year:"numeric"});
const tag = (text,warm=false) => `<span class="tag ${warm?"warm":""}">${esc(text)}</span>`;
const btn = (text,action,cls="",id="") => `<button type="button" class="${cls}" data-action="${esc(action)}" data-id="${esc(id)}">${esc(text)}</button>`;
const brand = '<div class="brand"><img src="/mark.svg" alt="">MediKiosk</div>';
const empty = text => `<p class="empty">${esc(text)}</p>`;
const formData = form => Object.fromEntries(new FormData(form));
function toast(message){
    feedback.textContent=message;
    clearTimeout(toast.timer);
    toast.timer=setTimeout(()=>feedback.textContent="",6500);
}
function report(error){
    const box=modal.open ? modal.querySelector(".error") : null;
    if(box) box.textContent=error.message;
    else toast(error.message);
}
async function api(path,method="GET",data,rawType){
    const headers={};
    if(state.me) headers["X-CSRF-Token"]=state.me.csrf;
    if(data!==undefined) headers["Content-Type"]=rawType || "application/json";
    const response=await fetch(path,{method,headers,body:data===undefined?undefined:rawType?data:JSON.stringify(data)});
    const result=await response.json();
    if(!response.ok){
        if(response.status===401 && state.me){state.me=null; modal.close(); signIn();}
        throw Error(result.error || "Request failed. Try again.");
    }
    return result;
}
function input(name,label,type="text",required=false,max=1500){
    return `<label>${esc(label)}<input name="${name}" type="${type}" ${required?"required":""} ${type==="password"?'minlength="12" autocomplete="new-password"':""} maxlength="${max}"></label>`;
}
function doctors(selected=""){
    return state.doctors.map(d=>`<option value="${esc(d.id)}" ${d.id===selected?"selected":""}>${esc(d.name)}</option>`).join("");
}
function intakeFields(){
    return Object.entries(intakeLabels).map(([key,label])=>`<label>${label}${key==="symptoms"?" *":""}<textarea name="${key}" maxlength="1500" ${key==="symptoms"?"required":""}></textarea></label>`).join("");
}
function registration(self){
    return `<form data-form="${self?"self":"intake"}" class="form"><div class="two">${input("name","Full name *","text",true,80)}
    <label>Date of birth *<input name="dob" type="date" required min="1900-01-01" max="${new Date().toISOString().slice(0,10)}"></label>
    ${input("contact","Contact number","tel",false,80)}
    <label>Assigned doctor *<select name="doctor" required><option value="">Choose doctor</option>${doctors()}</select></label></div>
    ${self?`<div class="two">${input("email","Email *","email",true,254)}${input("password","Password (12+ characters) *","password",true,128)}</div>`:""}
    <h3>Visit information</h3><div class="grid">${intakeFields()}</div><div class="actions"><button class="primary">${self?"Create patient account":"Register patient"}</button>
    ${self?btn("Back to sign in","signin"):btn("Cancel","patients")}</div></form>`;
}
function signIn(){
    state.detail=null;
    app.innerHTML=`<div class="login"><section class="pane">${brand}<div><div class="eyebrow">Hospital workspace</div>
    <h1>Patient intake &amp; record review</h1><p>Register a visit, verify medical documents and review the evidence behind each summary.</p></div><small>SIH26047 · Academic demonstration</small></section>
    <main class="signin" id="main"><p class="eyebrow">Secure access</p><h2>Sign in</h2><p class="muted">Use your hospital or patient account.</p>
    <form class="form" data-form="login"><label>Email address<input name="email" type="email" required autocomplete="username"></label>
    <label>Password<input name="password" type="password" required autocomplete="current-password"></label><button class="primary">Sign in</button></form>
    <hr class="divider"><p class="muted small">First visit?</p>${btn("Register as a patient","self","ghost")}</main></div>`;
}
function heading(kicker,title,sub="",action=""){
    return `<header class="head"><div><div class="eyebrow muted">${esc(kicker)}</div><h1>${esc(title)}</h1>${sub?`<p class="muted">${esc(sub)}</p>`:""}</div>${action}</header>`;
}
function layout(content){
    const role=state.me.role;
    let pages=role==="admin"?["activity","accounts","retention"]:role==="staff"?["patients","register"]:["patients"];
    const icons={patients:"▦",register:"+",activity:"≋",accounts:"◎",retention:"▤"};
    app.innerHTML=`<div class="shell"><aside>${brand}<nav aria-label="Workspace">${pages.map(page=>
        `<button class="${(state.page===page || (page==="patients"&&state.page==="detail"))?"active":""}" data-action="${page}"><span aria-hidden="true" class="ico">${icons[page]}</span>${esc(role==="patient"?"My records":titles[page])}</button>`).join("")}</nav>
        <div class="identity"><strong>${esc(state.me.name)}</strong><small>${esc(role[0].toUpperCase()+role.slice(1))} access</small>${btn("Sign out","logout","logout")}</div></aside>
        <div><div class="top"><span><span class="dot"></span>Hospital workspace</span><span>SIH26047 · Academic demo</span></div><main id="main" class="content">${content}</main></div></div>`;
}
function stats(items){return `<div class="stats">${items.map(([value,label])=>`<div class="stat"><small>${esc(label)}</small><strong>${esc(value)}</strong></div>`).join("")}</div>`;}
function initials(name){return name.split(/\s+/).map(n=>n[0]).slice(0,2).join("");}
function patientRows(rows){
    return rows.map(p=>`<button class="row" data-action="detail" data-id="${esc(p.id)}">
    <span class="person grow"><span class="avatar">${esc(initials(p.name))}</span><span>${esc(p.name)}<small class="meta">${esc(p.id)}</small></span></span>
    <span class="date"><small>${esc(p.doctor_name)}</small></span><span>${tag(p.visits+" visit"+(p.visits===1?"":"s"))} ›</span></button>`).join("") || empty("No matching patients.");
}
async function patients(){
    state.page="patients"; state.detail=null;
    state.patients=await api("/api/patients");
    const own=state.me.role==="patient";
    layout(heading(own?"Patient portal":"Clinical workspace",own?"My records":"Patient register",own?"Open your record to view visits and approved summaries.":"Find a patient and open their visit history.",state.me.role==="staff"?btn("+ Register patient","register","primary"):"")
       +stats([[state.patients.length, "Patients in view"],[state.patients.reduce((n,p)=>n+p.visits,0),"Recorded visits"],[new Set(state.patients.map(x=>x.doctor_name)).size,"Assigned doctors"]])
       +`<section class="card"><h2>${own?"Your patient file":"Patient directory"}</h2><form class="toolbar" data-form="search">
       <input name="q" placeholder="Search by name or patient ID" aria-label="Search patients"><select aria-label="Filter by doctor" name="doctor"><option value="">All doctors</option>${doctors()}</select><button>Search</button></form><div id="rows">${patientRows(state.patients)}</div></section>`);
}
function dialog(title,content){
    modal.innerHTML=`<div class="between"><h2>${esc(title)}</h2>${btn("Close","close","ghost")}</div>${content}<p class="error space" role="alert"></p>`;
    modal.showModal();
}
function documentRow(d,r){
    const staff=state.me.role!=="patient";
    return `<details><summary>${esc(d.filename)} · ${esc(d.status==="review"?"Needs verification":d.status==="failed"?"Needs transcription":"Verified")}</summary>
       <div class="space small muted">${esc(d.kind)} · ${esc(d.engine)}</div>
       <div class="actions space"><a class="button" href="/api/documents/${esc(d.id)}/file" download>Download original</a></div>
       <details><summary>Original extraction</summary><pre>${esc(d.raw_text||"No readable text. Check the original.")}</pre></details>
       ${staff?`<form class="form space" data-form="verify" data-id="${d.id}" data-revision="${r.revision}">
       <label>Reviewed transcription<textarea name="text" maxlength="32000" required>${esc(d.verified_text??d.raw_text)}</textarea></label>
       <div><button>Verify transcription</button></div></form>`:`<p class="quote">${esc(d.verified_text||"Awaiting clinical verification.")}</p>`}</details>`;
}
function summaryView(s,r){
    const approved=Boolean(s.approved), stale=s.source_revision!==r.revision;
    return `<details ${s.id===r.summaries[0].id?"open":""}><summary>${approved?"Approved summary":"Review draft"} · ${esc(date(s.created))}</summary>
      <p class="small muted space">${esc(s.engine)} · v${s.version}${approved?" · "+esc(s.doctor_name):""}</p>
      ${stale&&!approved?'<p class="notice space">Source material changed. Generate a new draft before approval.</p>':""}
      ${Object.entries(state.detail.labels).map(([key,title])=>`<h3 class="section">${esc(title)}</h3>${s.body.sections[key].length?s.body.sections[key].map(row=>`<p class="quote">${esc(row.text)}</p><small>${esc(row.source)}</small>`).join(""):'<small>No evidence selected.</small>'}`).join("")}
      ${s.body.doctor_note?`<h3 class="section">Doctor’s note</h3><p class="quote">${esc(s.body.doctor_note)}</p>`:""}
      <div class="actions space">${approved?`<a class="button primary" href="/api/summaries/${esc(s.id)}/pdf" download>Export approved PDF</a>`:stale?"":btn("Edit and review","review","primary",s.id)}</div></details>`;
}
async function detail(id,rid){
    const data=await api("/api/patients/"+encodeURIComponent(id));
    state.detail=data; state.page="detail";
    const p=data.patient, r=data.records.find(x=>x.id===rid)||data.records[0];
    state.record=r;
    layout(heading("Patient record",p.name,p.id+" · DOB "+p.dob,btn("Back to register","patients"))
       +`<section class="card tint"><div class="between"><div><small>Assigned clinician</small><strong>${esc(p.doctor_name)}</strong></div>${btn("+ Add visit","visit")}</div></section>
       <section class="card"><div class="between"><h2>Visit history</h2>${tag(data.records.length+" total")}</div>
       <label class="field space">Selected visit<select id="visit-select">${data.records.map(v=>`<option value="${v.id}" ${v.id===r.id?"selected":""}>${esc(date(v.created))} · ${esc(v.id)}</option>`).join("")}</select></label>
       <details><summary>Patient intake</summary>${Object.entries(intakeLabels).map(([k,v])=>`<h3 class="section">${esc(v)}</h3><p class="quote">${esc(r.intake[k]||"Not recorded")}</p>`).join("")}</details></section>
       <section class="card"><div class="between"><div><h2>Medical documents</h2><small>Verify each transcription before summary generation.</small></div>${btn("Upload document","upload")}</div>
       ${r.documents.map(d=>documentRow(d,r)).join("")||empty("No documents attached to this visit.")}</section>
       <section class="card"><div class="between"><div><h2>Clinical summaries</h2><small>Doctor approval is required for PDF export.</small></div>
       ${state.me.role==="doctor"?btn("Generate draft","generate","primary"):""}</div>${r.summaries.map(s=>summaryView(s,r)).join("")||empty("No summaries available.")}</section>`);
}
const refresh=()=>detail(state.detail.patient.id,state.record.id);
function table(headers,rows){
    return `<div class="table"><table><thead><tr>${headers.map(h=>`<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
async function admin(page){
    const a=await api("/api/admin"); state.page=page; state.admin=a;
    let content=heading("Administration",titles[page],"",page==="accounts"?btn("+ Add account","newuser","primary"):"");
    if(page==="activity"){
        content+=stats([[a.stats.patients,"Registered patients"],[a.stats.documents,"Uploaded documents"],[a.stats.approvals,"Approved summaries"]]);
        content+=`<section class="card"><h2>Document processing</h2><div class="chips space">${a.processing.map(p=>tag(p.status+" · "+p.n)).join("")||empty("No documents processed yet.")}</div></section>
        <section class="card"><h2>Recent audit log</h2>${table(["Time","Actor","Activity","Record"],a.audit.map(l=>[esc(new Date(l.created).toLocaleString()),esc(l.actor||"System"),esc(l.action),esc(l.target)]))}</section>`;
    } else if(page==="accounts"){
        content+=`<section class="card">${a.users.map(u=>`<div class="row"><span class="grow"><strong>${esc(u.name)}</strong><small>${esc(u.email)}</small></span>${tag(u.active?u.role:"Disabled",!u.active)}${u.id!==state.me.id?btn("Manage","edituser","",u.id):""}</div>`).join("")}</section>
        <section class="card"><h2>Role permissions</h2>${table(["Role","Granted capabilities"],["admin","doctor","staff","patient"].map(role=>[esc(role),esc(a.roles.filter(p=>p.role===role).map(p=>p.capability).join(", "))]))}</section>`;
    } else {
        content+=`<section class="card"><h2>Record administration</h2><p class="muted">Assign a clinician or delete a patient file by ID.</p>${a.patients.map(p=>`<div class="row"><span class="meta grow">${esc(p.id)}</span>${btn("Reassign","assign","",p.id)}${btn("Delete","delete","danger",p.id)}</div>`).join("")||empty("No patients registered.")}</section>`;
    }
    layout(content);
}
function reviewDialog(id){
    const s=state.record.summaries.find(s=>s.id===id);
    dialog("Doctor review",`<form class="form" data-form="review" data-id="${s.id}" data-version="${s.version}">
       <p class="notice">Compare each section with the verified sources. Edited sections are attributed to you.</p>
       ${Object.entries(state.detail.labels).map(([k,v])=>`<label>${esc(v)}<textarea name="${k}" maxlength="12000">${esc(s.body.sections[k].map(x=>x.text).join("\n"))}</textarea></label>`).join("")}
       <label>Doctor’s review note<textarea name="doctor_note" maxlength="5000">${esc(s.body.doctor_note)}</textarea></label>
       <div class="actions"><button name="intent" value="save">Save draft</button><button class="primary" name="intent" value="approve">Approve summary</button></div></form>`);
}
async function action(name,id){
    switch(name){
    case "signin": signIn(); break;
    case "close": modal.close(); break;
    case "self":
        state.doctors=await api("/api/doctors");
        app.innerHTML=`<main id="main" class="content">${brand}<div class="section">${heading("Patient kiosk","New patient registration","Use fictional information for this academic demonstration.")}</div><section class="card">${registration(true)}</section></main>`; break;
    case "patients": await patients(); break;
    case "register": state.page=name;layout(heading("Intake desk","Register patient","Fields marked * are required.")+`<section class="card">${registration(false)}</section>`);break;
    case "logout": await api("/api/logout","POST",{}); state.me=null;state.admin=null;state.patients=[];state.record=null;signIn();break;
    case "detail": await detail(id);break;
    case "visit": dialog("Add a visit",`<form class="form" data-form="visit">${intakeFields()}<button class="primary">Save visit</button></form>`);break;
    case "upload": dialog("Upload medical document",`<form data-form="upload" class="form"><label>Document type<select name="kind"><option>Lab report</option><option>Prescription</option><option>Discharge summary</option><option>Other</option></select></label>
        <label>Choose file<input type="file" name="file" accept=".pdf,.png,.jpg,.jpeg" required></label><small>PDF, PNG or JPEG · 6 MB maximum · up to 8 PDF pages</small><button class="primary">Upload and extract text</button></form>`);break;
    case "generate": await api("/api/visits/"+state.record.id+"/summaries","POST",{});await refresh();toast("Draft ready for doctor review.");break;
    case "review":reviewDialog(id);break;
    case "accounts":case "activity":case "retention":await admin(name);break;
    case "newuser": dialog("Create staff account",`<form class="form" data-form="newuser">${input("name","Display name","text",true,80)}${input("email","Email","email",true,254)}${input("password","Initial password (12+ characters)","password",true,128)}<label>Role<select name="role"><option>staff</option><option>doctor</option><option>admin</option></select></label><button class="primary">Create account</button></form>`);break;
    case "edituser":{
        const u=state.admin.users.find(x=>x.id===id);
        dialog("Manage "+u.name,`<form class="form" data-form="edituser" data-id="${id}"><label>Role<select name="role">${["staff","doctor","admin"].map(r=>`<option ${r===u.role?"selected":""}>${r}</option>`).join("")}</select></label><label>Account status<select name="active"><option value="1">Enabled</option><option value="0" ${u.active?"":"selected"}>Disabled</option></select></label><button>Save permissions</button></form>`);break;}
    case "assign":dialog("Assign clinician",`<form class="form" data-form="assign" data-id="${id}"><label>Doctor<select name="doctor" required>${doctors()}</select></label><button>Save assignment</button></form>`);break;
    case "delete":dialog("Delete patient file",`<form class="form" data-form="delete" data-id="${id}"><p class="notice">This permanently removes all visits, uploads and summaries for ${esc(id)}. The audit log is retained.</p>${input("confirm","Enter the patient ID to confirm","text",true,60)}<button class="danger">Permanently delete</button></form>`);break;
    }
}
async function home(){
    state.doctors=await api("/api/doctors");
    if(state.me.role==="admin")await admin("activity");else await patients();
}
async function submit(form,submitter){
    const kind=form.dataset.form, data=formData(form), id=form.dataset.id;
    switch(kind){
    case "login":state.me=await api("/api/login","POST",data);await home();break;
    case "self":{const p=await api("/api/register","POST",data);signIn();toast("Account created. Your patient ID is "+p.id+". Sign in to continue.");break;}
    case "intake":{const p=await api("/api/patients","POST",data);await detail(p.id);toast("Patient registered.");break;}
    case "search":{
        const rows=await api("/api/patients?"+new URLSearchParams(data));
        document.querySelector("#rows").innerHTML=patientRows(rows);break;}
    case "visit":{const v=await api("/api/patients/"+state.detail.patient.id+"/visits","POST",data);modal.close();await detail(state.detail.patient.id,v.id);break;}
    case "upload":{
        const file=data.file;
        if(file.size>6*1024*1024)throw Error("Choose a file smaller than 6 MB.");
        const q=new URLSearchParams({filename:file.name,kind:data.kind});
        const mime=file.type||({pdf:"application/pdf",png:"image/png",jpg:"image/jpeg",jpeg:"image/jpeg"})[file.name.split(".").pop().toLowerCase()];
        const d=await api("/api/visits/"+state.record.id+"/documents?"+q,"POST",file,mime);
        modal.close();await refresh();toast(d.status==="failed"?"Document saved. Manual transcription is required.":"Document extracted. Review the transcription.");break;}
    case "verify":await api("/api/documents/"+id+"/verify","POST",{text:data.text,revision:Number(form.dataset.revision)});await refresh();toast("Transcription verified.");break;
    case "review":{
        const approve=submitter.value==="approve";
        if(approve&&!window.confirm("Approve and lock this summary for PDF export?"))return;
        const {doctor_note,...edits}=data;
        await api("/api/summaries/"+id+"/review","POST",{approve,edits,doctor_note,version:Number(form.dataset.version)});
        modal.close();await refresh();toast(approve?"Summary approved. PDF is ready.":"Draft saved.");break;}
    case "newuser": await api("/api/admin/users","POST",data);modal.close();await home();await admin("accounts");toast("Account created.");break;
    case "edituser":await api("/api/admin/users/"+id,"PATCH",{role:data.role,active:data.active==="1"});modal.close();await home();await admin("accounts");toast("Permissions saved.");break;
    case "assign":case "delete":await api("/api/admin/patients/"+id,kind==="assign"?"PATCH":"DELETE",data);modal.close();await admin("retention");toast("Patient records updated.");break;
    }
}
let busy=false;
async function task(button,fn){
    if(busy) return;
    busy=true;
    const progress=document.createElement("div");progress.className="progress";progress.setAttribute("role","progressbar");progress.setAttribute("aria-label","Processing");document.body.append(progress);
    if(button)button.disabled=true;
    try{await fn();}catch(e){report(e);}finally{busy=false;progress.remove();if(button)button.disabled=false;}
}
document.addEventListener("click",e=>{const b=e.target.closest("[data-action]");if(b)task(b,()=>action(b.dataset.action,b.dataset.id));});
document.addEventListener("submit",e=>{e.preventDefault();task(e.submitter,()=>submit(e.target,e.submitter));});
document.addEventListener("change",e=>{if(e.target.id==="visit-select")task(null,()=>detail(state.detail.patient.id,e.target.value));});
(async()=>{try{state.me=await api("/api/me");await home();}catch{signIn();}})();

