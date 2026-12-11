import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, ArrowRight, Lock, Mail, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

const DEMO_ACCOUNTS = [
  {
    label: "Doctor (Dr. Ananya Sharma)",
    email: "dr.sharma@medikiosk.local",
    password: "Doctor@MediKiosk2026!",
    desc: "Review intake, generate & approve AI summaries, export PDFs",
  },
  {
    label: "Intake Kiosk Staff",
    email: "intake@medikiosk.local",
    password: "Intake@MediKiosk2026!",
    desc: "Register patients, submit vitals/symptoms, upload & verify OCR",
  },
  {
    label: "Hospital Administrator",
    email: "admin@medikiosk.local",
    password: "Admin@MediKiosk2026!",
    desc: "Manage staff/doctors, RBAC permissions, monitor OCR & audit logs",
  },
];

export function LoginPage() {
  const { login } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      notify(`Signed in as ${user.full_name}`, "success");
      if (user.role === "admin") navigate("/admin");
      else if (user.role === "doctor") navigate("/doctor");
      else navigate("/kiosk");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unable to sign in";
      setError(msg);
      notify(msg, "error");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="grid min-h-screen bg-slate-50 lg:grid-cols-2">
      {/* Left Clinical Hero */}
      <div className="hidden flex-col justify-between bg-gradient-to-br from-slate-900 via-teal-950 to-teal-900 p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-500 text-white shadow-lg">
            <Activity className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">MediKiosk</h1>
            <p className="text-xs text-teal-300">SIH26047 &bull; Hospital Clinical Intake System</p>
          </div>
        </div>

        <div className="max-w-lg space-y-6">
          <h2 className="text-3xl leading-tight font-bold">
            Streamlined patient intake, OCR record digitization, and physician-verified AI summaries.
          </h2>
          <p className="text-sm leading-relaxed text-slate-300">
            Designed to reduce triage bottlenecks while keeping licensed clinicians firmly in control.
            Every AI summary explicitly separates source-grounded facts from missing or uncertain details
            and requires doctor approval before export.
          </p>
          <div className="grid grid-cols-2 gap-4 pt-2 text-xs">
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">
              <div className="font-semibold text-teal-300">Hybrid OCR Engine</div>
              <p className="mt-1 text-slate-300">Direct digital PDF extraction + OpenCV/Tesseract scan processing</p>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">
              <div className="font-semibold text-teal-300">Zero Autonomous Diagnosis</div>
              <p className="mt-1 text-slate-300">Structured non-diagnostic synthesis with mandatory doctor sign-off</p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <ShieldAlert className="h-4 w-4 text-amber-400" />
          <span>Academic Clinical Workflow System &bull; Synthetic Demo Data Only</span>
        </div>
      </div>

      {/* Right Sign-In Form */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="flex items-center gap-3 lg:hidden">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-600 text-white">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <div className="text-lg font-bold text-slate-900">MediKiosk</div>
              <div className="text-xs text-slate-500">Clinical Intake &amp; AI Summarization</div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">
            <h2 className="text-xl font-bold text-slate-900">Staff &amp; Clinician Sign In</h2>
            <p className="mt-1 text-sm text-slate-500">
              Authenticate with your hospital role credentials to continue.
            </p>

            {error && (
              <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700 uppercase">
                  Hospital Email
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@medikiosk.local"
                    className="w-full rounded-xl border border-slate-300 py-2.5 pr-4 pl-10 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700 uppercase">
                  Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="w-full rounded-xl border border-slate-300 py-2.5 pr-4 pl-10 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-teal-800 disabled:opacity-60"
              >
                <span>{submitting ? "Signing in..." : "Sign In"}</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </form>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <div className="mb-3 text-xs font-semibold tracking-wide text-slate-500 uppercase">
              Demonstration Accounts (Click to Autofill)
            </div>
            <div className="space-y-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword(acc.password);
                  }}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/80 px-3.5 py-2.5 text-left transition hover:border-teal-400 hover:bg-teal-50/40"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-900">{acc.label}</span>
                    <span className="font-mono text-[11px] text-teal-700">{acc.email}</span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-slate-500">{acc.desc}</p>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
