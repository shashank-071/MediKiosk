# MediKiosk (SIH26047) — System Architecture & Database Design

## 1. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Client Layer (React + TypeScript + Tailwind CSS)"]
        KioskUI["Patient Intake Kiosk UI"]
        DocUI["Doctor Review & Approval Workbench"]
        AdminUI["Admin Governance & Audit Console"]
    end

    subgraph Security["API Gateway & Security Middleware (FastAPI)"]
        Auth["JWT Auth & RBAC Guard"]
        UploadGuard["MIME / Magic-Byte / Size Validator"]
        Sanitizer["Pydantic Strict Validation & Sanitizer"]
        AuditMW["Immutable Audit Logger"]
    end

    subgraph Services["Core Backend Services (Python FastAPI)"]
        PatientSvc["Patient & Intake Service"]
        DocSvc["Document Storage Service"]
        OCRSvc["Hybrid OCR Pipeline (PyMuPDF + OpenCV + Tesseract)"]
        AISvc["AI Summarization Service (Gemini / Groq / Ollama)"]
        PDFSvc["Clinical PDF Report Exporter (ReportLab)"]
    end

    subgraph Data["Persistent Storage Layer"]
        PG[("PostgreSQL 16 Relational DB")]
        FS[("Encrypted/Isolated Local File Storage")]
    end

    Client -->|HTTPS / REST JSON + Bearer JWT| Security
    Security --> Services
    PatientSvc --> PG
    DocSvc --> PG
    DocSvc --> FS
    OCRSvc --> FS
    OCRSvc --> PG
    AISvc --> PG
    PDFSvc --> PG
    AuditMW --> PG
```

## 2. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : assigned_to
    ROLES ||--o{ USERS : has
    USERS ||--o| DOCTORS : profile
    USERS ||--o{ AUDIT_LOGS : performs

    PATIENTS ||--o{ MEDICAL_RECORDS : submits
    PATIENTS ||--o{ UPLOADED_DOCUMENTS : owns
    PATIENTS ||--o{ AI_SUMMARIES : summarized_for

    MEDICAL_RECORDS ||--o{ UPLOADED_DOCUMENTS : attaches
    MEDICAL_RECORDS ||--o{ AI_SUMMARIES : informs

    UPLOADED_DOCUMENTS ||--o| OCR_RESULTS : produces
    AI_SUMMARIES ||--o| APPROVED_SUMMARIES : finalized_as
    DOCTORS ||--o{ APPROVED_SUMMARIES : approves
    DOCTORS ||--o{ MEDICAL_RECORDS : assigned_to

    ROLES {
        int id PK
        string name UK
        string description
    }
    PERMISSIONS {
        int id PK
        string code UK
        string description
    }
    USERS {
        uuid id PK
        string email UK
        string full_name
        string password_hash
        int role_id FK
        bool is_active
        datetime created_at
    }
    DOCTORS {
        uuid id PK
        uuid user_id FK
        string registration_number UK
        string specialization
        string department
        bool is_available
    }
    PATIENTS {
        uuid id PK
        string patient_uid UK
        string full_name
        date date_of_birth
        string gender
        string phone
        string blood_group
        bool is_deleted
        datetime created_at
    }
    MEDICAL_RECORDS {
        uuid id PK
        uuid patient_id FK
        uuid assigned_doctor_id FK
        string visit_type
        text chief_complaint
        jsonb symptoms
        text medical_history
        jsonb existing_conditions
        jsonb allergies
        jsonb current_medications
        jsonb vitals
        string triage_priority
        string status
        datetime created_at
    }
    UPLOADED_DOCUMENTS {
        uuid id PK
        uuid patient_id FK
        uuid medical_record_id FK
        uuid uploaded_by FK
        string original_filename
        string stored_filename UK
        string mime_type
        int file_size_bytes
        string sha256_hash
        string document_type
        string processing_status
        datetime created_at
    }
    OCR_RESULTS {
        uuid id PK
        uuid document_id FK
        string engine_used
        text raw_text
        text verified_text
        float confidence_score
        int page_count
        bool is_verified
        uuid verified_by FK
        datetime verified_at
    }
    AI_SUMMARIES {
        uuid id PK
        uuid patient_id FK
        uuid medical_record_id FK
        string provider
        string model_name
        jsonb structured_summary
        jsonb uncertainty_flags
        string status
        uuid generated_by FK
        datetime created_at
    }
    APPROVED_SUMMARIES {
        uuid id PK
        uuid ai_summary_id FK
        uuid doctor_id FK
        jsonb final_summary
        text doctor_notes
        bool edits_made
        int export_count
        datetime approved_at
    }
    AUDIT_LOGS {
        uuid id PK
        uuid actor_user_id FK
        string actor_role
        string action
        string resource_type
        string resource_id
        string status
        string ip_address
        jsonb details
        datetime created_at
    }
```

## 3. End-to-End Data Flow Diagram (DFD)

```mermaid
flowchart LR
    P["Patient / Kiosk Staff"] -->|"1. Register & Intake Form"| API["FastAPI REST API"]
    API -->|"2. Generate Patient UID & Save"| DB[("PostgreSQL")]
    P -->|"3. Upload PDF / Image"| Upload["File Validator (MIME + Magic Bytes)"]
    Upload -->|"4. Store UUID-named File"| Store[("File Storage")]
    Upload -->|"5. Trigger OCR"| OCR["PyMuPDF + OpenCV + Tesseract"]
    OCR -->|"6. Raw Text + Confidence"| DB
    StaffOrDoc["Staff / Doctor"] -->|"7. Review & Verify OCR Text"| DB
    Doc["Doctor"] -->|"8. Request AI Summary"| AI["LLM Engine (Strict Grounded JSON)"]
    AI -->|"9. Draft Summary + Uncertainty Flags"| DB
    Doc -->|"10. Edit & Approve Summary"| DB
    Doc -->|"11. Export Clinical PDF"| PDF["ReportLab Generator"]
    PDF -->|"12. Download Signed Summary PDF"| Doc
```
