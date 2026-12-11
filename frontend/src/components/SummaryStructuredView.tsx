import { AlertTriangle, CheckCircle2, FileText } from "lucide-react";
import type { StructuredClinicalSummary } from "../types";

interface Props {
  summary: StructuredClinicalSummary;
}

const LIST_SECTIONS: Array<{ key: keyof StructuredClinicalSummary; label: string; highlight?: "warn" }> = [
  { key: "reported_symptoms", label: "Reported Symptoms" },
  { key: "existing_medical_conditions", label: "Existing Medical Conditions" },
  { key: "current_medications", label: "Current Medications" },
  { key: "known_allergies", label: "Known Allergies" },
  { key: "important_laboratory_findings", label: "Important Laboratory Findings" },
  { key: "previous_treatments", label: "Previous Treatments" },
  { key: "relevant_clinical_observations", label: "Relevant Clinical Observations" },
  { key: "missing_or_uncertain_information", label: "Missing or Uncertain Information", highlight: "warn" },
  { key: "extracted_facts_citations", label: "Source Grounding Citations" },
];

export function SummaryStructuredView({ summary }: Props) {
  return (
    <div className="space-y-4 text-sm">
      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
          <h4 className="mb-1.5 text-xs font-semibold tracking-wide text-teal-800 uppercase">
            Patient Overview
          </h4>
          <p className="leading-relaxed text-slate-800">{summary.patient_overview}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
          <h4 className="mb-1.5 text-xs font-semibold tracking-wide text-teal-800 uppercase">
            Medical History
          </h4>
          <p className="leading-relaxed text-slate-800">{summary.medical_history}</p>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {LIST_SECTIONS.map(({ key, label, highlight }) => {
          const rawVal = summary[key];
          const items = Array.isArray(rawVal) ? rawVal : [];
          const isWarn = highlight === "warn" && items.length > 0;
          return (
            <div
              key={key}
              className={`rounded-xl border p-4 ${
                isWarn ? "border-amber-200 bg-amber-50/60" : "border-slate-200 bg-white"
              }`}
            >
              <div className="mb-2 flex items-center gap-2">
                {isWarn ? (
                  <AlertTriangle className="h-4 w-4 text-amber-600" />
                ) : (
                  <FileText className="h-4 w-4 text-teal-700" />
                )}
                <h4 className="text-xs font-semibold tracking-wide text-slate-700 uppercase">
                  {label}
                </h4>
              </div>
              {items.length === 0 ? (
                <p className="text-xs text-slate-400 italic">None documented in source records.</p>
              ) : (
                <ul className="space-y-1 text-slate-700">
                  {items.map((item, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-600" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-teal-200 bg-teal-50/70 p-3.5 text-xs text-teal-900">
        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" />
        <p>{summary.clinical_disclaimer}</p>
      </div>
    </div>
  );
}
