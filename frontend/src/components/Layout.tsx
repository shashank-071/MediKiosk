import React, { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  ClipboardPlus,
  LogOut,
  Menu,
  ShieldCheck,
  Stethoscope,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout, hasPermission } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    {
      to: "/kiosk",
      label: "Patient Intake Kiosk",
      icon: ClipboardPlus,
      visible: hasPermission("patient:create"),
    },
    {
      to: "/doctor",
      label: "Doctor Workbench",
      icon: Stethoscope,
      visible: hasPermission("summary:approve") || hasPermission("summary:generate"),
    },
    {
      to: "/patients",
      label: "Patient Directory",
      icon: Users,
      visible: hasPermission("patient:read"),
    },
    {
      to: "/admin",
      label: "Admin & Audit",
      icon: ShieldCheck,
      visible: hasPermission("admin:stats") || hasPermission("admin:users"),
    },
  ].filter((item) => item.visible);

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-slate-900 text-slate-100">
      <div>
        <div className="flex items-center gap-3 border-b border-slate-800 px-5 py-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-600 text-white shadow">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-white">MediKiosk</div>
            <div className="text-[11px] font-medium text-teal-300">Clinical Intake &amp; AI</div>
          </div>
        </div>

        <nav className="space-y-1 px-3 py-4">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? "bg-teal-600 text-white shadow-sm"
                      : "text-slate-300 hover:bg-slate-800 hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-slate-800 p-4">
        <div className="mb-3 rounded-xl bg-slate-800/70 p-3">
          <div className="truncate text-sm font-semibold text-white">{user?.full_name}</div>
          <div className="truncate text-xs text-slate-400">{user?.email}</div>
          <div className="mt-1.5 inline-block rounded-md bg-teal-900/70 px-2 py-0.5 text-[11px] font-medium text-teal-300 uppercase">
            {user?.role?.replace("_", " ")}
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 px-3 py-2 text-sm font-medium text-slate-200 transition hover:bg-slate-800 hover:text-white"
        >
          <LogOut className="h-4 w-4" />
          <span>Sign Out</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setMobileOpen(false)} />
          <div className="relative z-50 w-64 max-w-[80vw]">{sidebarContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <div className="text-xs font-medium text-slate-500">
              Hospital Clinical Documentation System &bull; Project <span className="font-mono text-slate-700">SIH26047</span>
            </div>
          </div>
          <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            <span>Clinician Verification Required Before Finalization</span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
