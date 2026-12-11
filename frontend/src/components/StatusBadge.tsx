interface StatusBadgeProps {
  value: string;
}

const STYLES: Record<string, string> = {
  approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  ocr_verified: "bg-emerald-50 text-emerald-700 border-emerald-200",
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  ocr_completed: "bg-sky-50 text-sky-700 border-sky-200",
  summarized: "bg-indigo-50 text-indigo-700 border-indigo-200",
  pending_review: "bg-amber-50 text-amber-800 border-amber-200",
  intake_submitted: "bg-amber-50 text-amber-800 border-amber-200",
  under_review: "bg-sky-50 text-sky-700 border-sky-200",
  urgent: "bg-amber-50 text-amber-800 border-amber-200",
  routine: "bg-slate-100 text-slate-700 border-slate-200",
  emergency: "bg-rose-50 text-rose-700 border-rose-200",
  ocr_failed: "bg-rose-50 text-rose-700 border-rose-200",
  failure: "bg-rose-50 text-rose-700 border-rose-200",
};

export function StatusBadge({ value }: StatusBadgeProps) {
  const key = (value || "").toLowerCase();
  const cls = STYLES[key] || "bg-slate-100 text-slate-700 border-slate-200";
  const label = value.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${cls}`}
    >
      {label}
    </span>
  );
}
