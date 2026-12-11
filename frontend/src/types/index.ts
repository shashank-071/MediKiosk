export type RoleName = "admin" | "doctor" | "kiosk_staff";

export interface DoctorProfile {
  id: string;
  registration_number: string;
  specialization: string;
  department: string;
  phone?: string | null;
  is_available: boolean;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: RoleName;
  permissions: string[];
  is_active: boolean;
  doctor_profile?: DoctorProfile | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface Patient {
  id: string;
  patient_uid: string;
  full_name: string;
  date_of_birth: string;
  gender: string;
  phone: string;
  email?: string | null;
  address?: string | null;
  blood_group?: string | null;
  emergency_contact_name?: string | null;
  emergency_contact_phone?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PatientListResponse {
  items: Patient[];
  total: number;
  page: number;
  page_size: number;
}

export interface DoctorListItem {
  id: string;
  user_id: string;
  full_name: string;
  email: string;
  registration_number: string;
  specialization: string;
  department: string;
  is_available: boolean;
}

export interface MedicalRecord {
  id: string;
  patient_id: string;
  assigned_doctor_id?: string | null;
  visit_type: string;
  chief_complaint: string;
  reported_symptoms: string[];
  medical_history?: string | null;
  existing_conditions: string[];
  known_allergies: string[];
  current_medications: string[];
  previous_treatments?: string | null;
  vitals: Record<string, string | number | null>;
  triage_priority: "routine" | "urgent" | "emergency";
  status: string;
  notes?: string | null;
  assigned_doctor?: {
    id: string;
    registration_number: string;
    specialization: string;
    department: string;
    full_name?: string | null;
  } | null;
  created_at: string;
  updated_at: string;
}

export interface OCRResult {
  id: string;
  document_id: string;
  engine_used: string;
  raw_text: string;
  verified_text?: string | null;
  confidence_score?: number | null;
  page_count: number;
  preprocessing_notes?: string | null;
  is_verified: boolean;
  verified_by?: string | null;
  verified_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface UploadedDocument {
  id: string;
  patient_id: string;
  medical_record_id?: string | null;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  document_type: string;
  processing_status: string;
  processing_error?: string | null;
  created_at: string;
  ocr_result?: OCRResult | null;
}

export interface StructuredClinicalSummary {
  patient_overview: string;
  medical_history: string;
  reported_symptoms: string[];
  existing_medical_conditions: string[];
  current_medications: string[];
  known_allergies: string[];
  important_laboratory_findings: string[];
  previous_treatments: string[];
  relevant_clinical_observations: string[];
  missing_or_uncertain_information: string[];
  extracted_facts_citations: string[];
  clinical_disclaimer: string;
}

export interface ApprovedSummary {
  id: string;
  ai_summary_id: string;
  doctor_id: string;
  doctor_name?: string | null;
  doctor_registration_number?: string | null;
  final_summary: StructuredClinicalSummary;
  doctor_notes?: string | null;
  edits_made: boolean;
  export_count: number;
  last_exported_at?: string | null;
  approved_at: string;
  updated_at: string;
}

export interface AISummary {
  id: string;
  patient_id: string;
  medical_record_id?: string | null;
  provider: string;
  model_name: string;
  prompt_version: string;
  source_document_ids: string[];
  structured_summary: StructuredClinicalSummary;
  uncertainty_flags: string[];
  status: "pending_review" | "approved" | "superseded" | "rejected";
  created_at: string;
  approved_summary?: ApprovedSummary | null;
}

export interface AdminStats {
  total_patients: number;
  total_medical_records: number;
  pending_review_records: number;
  total_documents: number;
  documents_ocr_completed: number;
  documents_ocr_verified: number;
  documents_failed: number;
  total_ai_summaries: number;
  approved_summaries: number;
  total_users: number;
  active_doctors: number;
  recent_registrations_7d: number;
}

export interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  role: RoleName;
  is_active: boolean;
  last_login_at?: string | null;
  created_at: string;
  doctor_registration_number?: string | null;
  specialization?: string | null;
  department?: string | null;
  is_available?: boolean | null;
}

export interface AuditLogItem {
  id: string;
  actor_email?: string | null;
  actor_role: string;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  status: string;
  ip_address?: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface RoleItem {
  id: number;
  name: string;
  description: string;
  permissions: string[];
}

export interface PermissionItem {
  id: number;
  code: string;
  description: string;
}
