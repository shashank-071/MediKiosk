import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  ClipboardPlus,
  FileUp,
  Search,
  Sparkles,
  UserCheck,
  UserPlus,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import { useToast } from "../context/ToastContext";
import type { DoctorListItem, MedicalRecord, Patient, PatientListResponse, UploadedDocument } from "../types";

export function KioskIntakePage() {
  const { notify } = useToast();
  const navigate = useNavigate();

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [mode, setMode] = useState<"new" | "existing">("new");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<Patient[]>([]);
  const [searching, setSearching] = useState(false);

  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null);
  const [createdRecord, setCreatedRecord] = useState<MedicalRecord | null>(null);
  const [doctors, setDoctors] = useState<DoctorListItem[]>([]);

  // Step 1: New patient form
  const [fullName, setFullName] = useState("");
  const [dob, setDob] = useState("");
  const [gender, setGender] = useState("female");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [bloodGroup, setBloodGroup] = useState("O+");
  const [address, setAddress] = useState("");
  const [emName, setEmName] = useState("");
  const [emPhone, setEmPhone] = useState("");

  // Step 2: Clinical intake form
  const [assignedDoctorId, setAssignedDoctorId] = useState("");
  const [visitType, setVisitType] = useState("outpatient");
  const [triagePriority, setTriagePriority] = useState("routine");
  const [chiefComplaint, setChiefComplaint] = useState("");
  const [symptomsInput, setSymptomsInput] = useState("");
  const [medicalHistory, setMedicalHistory] = useState("");
  const [conditionsInput, setConditionsInput] = useState("");
  const [allergiesInput, setAllergiesInput] = useState("");
  const [medicationsInput, setMedicationsInput] = useState("");
  const [previousTreatments, setPreviousTreatments] = useState("");
  const [tempC, setTempC] = useState("");
  const [bp, setBp] = useState("");
  const [hr, setHr] = useState("");
  const [spo2, setSpo2] = useState("");

  // Step 3: Upload & OCR
  const [docType, setDocType] = useState("lab_report");
  const [uploading, setUploading] = useState(false);
  const [uploadedDocs, setUploadedDocs] = useState<UploadedDocument[]>([]);
  const [editingOcrId, setEditingOcrId] = useState<string | null>(null);
  const [ocrDraftText, setOcrDraftText] = useState("");
  const [savingOcr, setSavingOcr] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    apiRequest<DoctorListItem[]>("/admin/doctors")
      .then((list) => {
        setDoctors(list);
        if (list.length > 0) setAssignedDoctorId(list[0].id);
      })
      .catch(() => {});
  }, []);

  async function handleSearchPatients(e: React.FormEvent) {
    e.preventDefault();
    setSearching(true);
    try {
      const res = await apiRequest<PatientListResponse>(
        `/patients?q=${encodeURIComponent(searchQuery.trim())}&page_size=10`
      );
      setSearchResults(res.items);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Search failed", "error");
    } finally {
      setSearching(false);
    }
  }

  async function handleRegisterPatient(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const patient = await apiRequest<Patient>("/patients", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          date_of_birth: dob,
          gender,
          phone,
          email: email.trim() || null,
          blood_group: bloodGroup || null,
          address: address.trim() || null,
          emergency_contact_name: emName.trim() || null,
          emergency_contact_phone: emPhone.trim() || null,
        }),
      });
      setSelectedPatient(patient);
      notify(`Registered patient ${patient.full_name} (${patient.patient_uid})`, "success");
      setStep(2);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Registration failed", "error");
    } finally {
      setSubmitting(false);
    }
  }

  function splitCsv(val: string): string[] {
    return val
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
  }

  async function handleCreateIntakeRecord(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedPatient) return;
    setSubmitting(true);
    try {
      const vitals: Record<string, unknown> = {};
      if (tempC) vitals.temperature_c = Number(tempC);
      if (bp.trim()) vitals.blood_pressure = bp.trim();
      if (hr) vitals.heart_rate_bpm = Number(hr);
      if (spo2) vitals.spo2_percent = Number(spo2);

      const rec = await apiRequest<MedicalRecord>("/medical-records", {
        method: "POST",
        body: JSON.stringify({
          patient_id: selectedPatient.id,
          assigned_doctor_id: assignedDoctorId || null,
          visit_type: visitType,
          triage_priority: triagePriority,
          chief_complaint: chiefComplaint,
          reported_symptoms: splitCsv(symptomsInput),
          medical_history: medicalHistory.trim() || null,
          existing_conditions: splitCsv(conditionsInput),
          known_allergies: splitCsv(allergiesInput),
          current_medications: splitCsv(medicationsInput),
          previous_treatments: previousTreatments.trim() || null,
          vitals,
        }),
      });
      setCreatedRecord(rec);
      notify("Clinical intake record saved.", "success");
      setStep(3);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save intake record", "error");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !selectedPatient) return;
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("patient_id", selectedPatient.id);
      if (createdRecord) formData.append("medical_record_id", createdRecord.id);
      formData.append("document_type", docType);
      formData.append("file", file);

      const doc = await apiRequest<UploadedDocument>("/documents/upload", {
        method: "POST",
        body: formData,
      });
      setUploadedDocs((prev) => [doc, ...prev]);
      if (doc.processing_status === "ocr_completed") {
        notify(`Uploaded ${doc.original_filename} & extracted OCR text.`, "success");
        setEditingOcrId(doc.id);
        setOcrDraftText(doc.ocr_result?.raw_text || "");
      } else {
        notify(`Uploaded ${doc.original_filename}, OCR warning: ${doc.processing_error}`, "error");
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Upload failed", "error");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleVerifyOcr(docId: string) {
    if (!ocrDraftText.trim()) return;
    setSavingOcr(true);
    try {
      const updatedOcr = await apiRequest<UploadedDocument["ocr_result"]>(`/documents/${docId}/ocr`, {
        method: "PUT",
        body: JSON.stringify({ verified_text: ocrDraftText }),
      });
      setUploadedDocs((prev) =>
        prev.map((d) =>
          d.id === docId
            ? { ...d, processing_status: "ocr_verified", ocr_result: updatedOcr }
            : d
        )
      );
      setEditingOcrId(null);
      notify("OCR text verified and saved.", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to verify OCR text", "error");
    } finally {
      setSavingOcr(false);
    }
  }

  function resetKiosk() {
    setStep(1);
    setSelectedPatient(null);
    setCreatedRecord(null);
    setUploadedDocs([]);
    setFullName("");
    setDob("");
    setPhone("");
    setEmail("");
    setAddress("");
    setEmName("");
    setEmPhone("");
    setChiefComplaint("");
    setSymptomsInput("");
    setMedicalHistory("");
    setConditionsInput("");
    setAllergiesInput("");
    setMedicationsInput("");
    setPreviousTreatments("");
    setTempC("");
    setBp("");
    setHr("");
    setSpo2("");
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Patient Intake Kiosk</h1>
          <p className="text-sm text-slate-500">
            Register new or returning patients, record symptoms &amp; vitals, and digitize medical documents.
          </p>
        </div>
        {selectedPatient && (
          <div className="flex items-center gap-3 rounded-xl border border-teal-200 bg-teal-50 px-4 py-2 text-sm">
            <UserCheck className="h-4 w-4 text-teal-700" />
            <div>
              <span className="font-semibold text-teal-950">{selectedPatient.full_name}</span>
              <span className="ml-2 font-mono text-xs text-teal-700">{selectedPatient.patient_uid}</span>
            </div>
            <button
              type="button"
              onClick={resetKiosk}
              className="ml-2 text-xs font-semibold text-teal-800 underline hover:text-teal-950"
            >
              New Check-in
            </button>
          </div>
        )}
      </div>

      {/* Stepper */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { num: 1, title: "1. Patient Identification", icon: UserPlus },
          { num: 2, title: "2. Symptoms, History & Vitals", icon: ClipboardPlus },
          { num: 3, title: "3. Medical Records & OCR", icon: FileUp },
        ].map((item) => {
          const Icon = item.icon;
          const active = step === item.num;
          const done = step > item.num;
          return (
            <div
              key={item.num}
              className={`flex items-center gap-3 rounded-xl border px-4 py-3 text-sm font-medium ${
                active
                  ? "border-teal-600 bg-teal-50 text-teal-950"
                  : done
                    ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                    : "border-slate-200 bg-white text-slate-500"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{item.title}</span>
            </div>
          );
        })}
      </div>

      {/* Step 1 */}
      {step === 1 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-6 flex gap-2 border-b border-slate-200 pb-4">
            <button
              type="button"
              onClick={() => setMode("new")}
              className={`rounded-xl px-4 py-2 text-sm font-semibold transition ${
                mode === "new" ? "bg-teal-700 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              New Patient Registration
            </button>
            <button
              type="button"
              onClick={() => setMode("existing")}
              className={`rounded-xl px-4 py-2 text-sm font-semibold transition ${
                mode === "existing"
                  ? "bg-teal-700 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              Existing Patient Lookup
            </button>
          </div>

          {mode === "existing" ? (
            <div className="space-y-4">
              <form onSubmit={handleSearchPatients} className="flex gap-3">
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search by Patient UID (e.g. MK-2026-100101), name, or phone..."
                    className="w-full rounded-xl border border-slate-300 py-2.5 pr-4 pl-10 text-sm focus:border-teal-600 focus:outline-none"
                  />
                </div>
                <button
                  type="submit"
                  disabled={searching}
                  className="rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                >
                  {searching ? "Searching..." : "Search"}
                </button>
              </form>

              {searchResults.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
                  Search above to select an existing patient record for check-in.
                </div>
              ) : (
                <div className="divide-y divide-slate-200 rounded-xl border border-slate-200">
                  {searchResults.map((p) => (
                    <div key={p.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                      <div>
                        <div className="font-semibold text-slate-900">
                          {p.full_name}{" "}
                          <span className="ml-2 font-mono text-xs text-teal-700">{p.patient_uid}</span>
                        </div>
                        <div className="text-xs text-slate-500">
                          DOB: {p.date_of_birth} &bull; {p.gender} &bull; {p.phone}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedPatient(p);
                          setStep(2);
                        }}
                        className="rounded-xl bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800"
                      >
                        Select &amp; Continue
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <form onSubmit={handleRegisterPatient} className="grid gap-4 md:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Full Name *</label>
                <input
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Date of Birth *</label>
                <input
                  type="date"
                  required
                  value={dob}
                  onChange={(e) => setDob(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Gender *</label>
                <select
                  value={gender}
                  onChange={(e) => setGender(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                >
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="other">Other</option>
                  <option value="prefer_not_to_say">Prefer not to say</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Phone Number *</label>
                <input
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91-98XXXXXXXX"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Blood Group</label>
                <select
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                >
                  {["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-", "Unknown"].map((bg) => (
                    <option key={bg} value={bg}>
                      {bg}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Email (Optional)</label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                />
              </div>
              <div className="md:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-slate-700">Address</label>
                <input
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Emergency Contact Name</label>
                <input
                  value={emName}
                  onChange={(e) => setEmName(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Emergency Contact Phone</label>
                <input
                  value={emPhone}
                  onChange={(e) => setEmPhone(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
                />
              </div>
              <div className="flex justify-end md:col-span-2">
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-xl bg-teal-700 px-6 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                >
                  {submitting ? "Generating Patient ID..." : "Register & Proceed to Intake"}
                </button>
              </div>
            </form>
          )}
        </div>
      )}

      {/* Step 2 */}
      {step === 2 && selectedPatient && (
        <form
          onSubmit={handleCreateIntakeRecord}
          className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
        >
          <div className="grid gap-4 md:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Assign Doctor</label>
              <select
                value={assignedDoctorId}
                onChange={(e) => setAssignedDoctorId(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              >
                <option value="">Unassigned (General Queue)</option>
                {doctors.map((d) => (
                  <option key={d.id} value={d.id}>
                    Dr. {d.full_name} ({d.department})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Visit Type</label>
              <select
                value={visitType}
                onChange={(e) => setVisitType(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              >
                <option value="outpatient">Outpatient</option>
                <option value="follow_up">Follow-up</option>
                <option value="emergency">Emergency</option>
                <option value="diagnostic">Diagnostic</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Triage Priority</label>
              <select
                value={triagePriority}
                onChange={(e) => setTriagePriority(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              >
                <option value="routine">Routine</option>
                <option value="urgent">Urgent</option>
                <option value="emergency">Emergency</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Chief Complaint *</label>
            <textarea
              required
              rows={2}
              value={chiefComplaint}
              onChange={(e) => setChiefComplaint(e.target.value)}
              placeholder="Primary reason for visit and duration..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
            />
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Reported Symptoms (comma-separated)
              </label>
              <input
                value={symptomsInput}
                onChange={(e) => setSymptomsInput(e.target.value)}
                placeholder="Fever, Dry cough, Fatigue"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Existing Conditions (comma-separated)
              </label>
              <input
                value={conditionsInput}
                onChange={(e) => setConditionsInput(e.target.value)}
                placeholder="Type 2 Diabetes, Hypertension"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Known Allergies (comma-separated)
              </label>
              <input
                value={allergiesInput}
                onChange={(e) => setAllergiesInput(e.target.value)}
                placeholder="Penicillin, Sulfa drugs"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Current Medications (comma-separated)
              </label>
              <input
                value={medicationsInput}
                onChange={(e) => setMedicationsInput(e.target.value)}
                placeholder="Metformin 500mg BD, Amlodipine 5mg OD"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Medical History</label>
              <textarea
                rows={2}
                value={medicalHistory}
                onChange={(e) => setMedicalHistory(e.target.value)}
                placeholder="Past diagnoses, surgeries, hospitalizations..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Previous Treatments</label>
              <textarea
                rows={2}
                value={previousTreatments}
                onChange={(e) => setPreviousTreatments(e.target.value)}
                placeholder="Prior therapies or interventions..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 rounded-xl border border-slate-200 bg-slate-50 p-4 md:grid-cols-4">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Temp (°C)</label>
              <input
                type="number"
                step="0.1"
                value={tempC}
                onChange={(e) => setTempC(e.target.value)}
                placeholder="37.2"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Blood Pressure</label>
              <input
                value={bp}
                onChange={(e) => setBp(e.target.value)}
                placeholder="120/80"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Heart Rate (bpm)</label>
              <input
                type="number"
                value={hr}
                onChange={(e) => setHr(e.target.value)}
                placeholder="78"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">SpO2 (%)</label>
              <input
                type="number"
                value={spo2}
                onChange={(e) => setSpo2(e.target.value)}
                placeholder="98"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex justify-between">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="rounded-xl border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Back
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-teal-700 px-6 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {submitting ? "Saving Intake..." : "Save Intake & Upload Records"}
            </button>
          </div>
        </form>
      )}

      {/* Step 3 */}
      {step === 3 && selectedPatient && (
        <div className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-5">
            <div className="flex flex-wrap items-end gap-4">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Document Category</label>
                <select
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  className="rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
                >
                  <option value="lab_report">Laboratory Report</option>
                  <option value="prescription">Prescription</option>
                  <option value="discharge_summary">Discharge Summary</option>
                  <option value="imaging_report">Imaging Report</option>
                  <option value="other">Other Medical Document</option>
                </select>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-teal-800">
                <FileUp className="h-4 w-4" />
                <span>{uploading ? "Extracting OCR..." : "Upload PDF / JPG / PNG"}</span>
                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png"
                  onChange={handleFileUpload}
                  disabled={uploading}
                  className="hidden"
                />
              </label>
            </div>

            <button
              type="button"
              onClick={() => navigate(`/patients/${selectedPatient.id}`)}
              className="inline-flex items-center gap-2 rounded-xl border border-teal-700 px-5 py-2.5 text-sm font-semibold text-teal-800 hover:bg-teal-50"
            >
              <Sparkles className="h-4 w-4" />
              <span>Open Full Patient Chart</span>
            </button>
          </div>

          {uploadedDocs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
              Upload prescriptions, lab reports, or discharge summaries (PDF, JPG, PNG up to 10 MB) to run automatic OCR extraction.
            </div>
          ) : (
            <div className="space-y-4">
              {uploadedDocs.map((doc) => (
                <div key={doc.id} className="rounded-xl border border-slate-200 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-slate-900">{doc.original_filename}</div>
                      <div className="text-xs text-slate-500">
                        {doc.document_type.replace("_", " ")} &bull; {(doc.file_size_bytes / 1024).toFixed(1)} KB
                        {doc.ocr_result && (
                          <>
                            {" "}
                            &bull; Engine: <span className="font-mono">{doc.ocr_result.engine_used}</span>
                            {doc.ocr_result.confidence_score !== null &&
                              doc.ocr_result.confidence_score !== undefined && (
                                <> &bull; Confidence: {doc.ocr_result.confidence_score}%</>
                              )}
                          </>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge value={doc.processing_status} />
                      {doc.ocr_result && editingOcrId !== doc.id && (
                        <button
                          type="button"
                          onClick={() => {
                            setEditingOcrId(doc.id);
                            setOcrDraftText(doc.ocr_result?.verified_text || doc.ocr_result?.raw_text || "");
                          }}
                          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                        >
                          Review &amp; Correct OCR
                        </button>
                      )}
                    </div>
                  </div>

                  {editingOcrId === doc.id && (
                    <div className="mt-4 space-y-3 border-t border-slate-100 pt-3">
                      <label className="block text-xs font-semibold text-slate-700">
                        Extracted Text (Verify or correct inaccuracies before clinical review)
                      </label>
                      <textarea
                        rows={6}
                        value={ocrDraftText}
                        onChange={(e) => setOcrDraftText(e.target.value)}
                        className="w-full rounded-xl border border-slate-300 p-3 font-mono text-xs focus:border-teal-600 focus:outline-none"
                      />
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setEditingOcrId(null)}
                          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-600"
                        >
                          Cancel
                        </button>
                        <button
                          type="button"
                          disabled={savingOcr}
                          onClick={() => handleVerifyOcr(doc.id)}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          <span>{savingOcr ? "Saving..." : "Confirm & Verify Text"}</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
