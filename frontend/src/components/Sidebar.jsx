import { NavLink } from "react-router-dom";
import {
  BriefcaseBusiness,
  FileSearch,
  GraduationCap,
  LayoutDashboard,
  Mic,
  Settings,
  Sparkles,
  SquareKanban,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/resume", label: "Resume Analyzer", icon: FileSearch },
  { to: "/jobs", label: "Job Matching", icon: BriefcaseBusiness },
  { to: "/skills", label: "Skill Gap", icon: GraduationCap },
  { to: "/interview", label: "Interview Prep", icon: Mic },
  { to: "/applications", label: "Applications", icon: SquareKanban },
  { to: "/profile", label: "Profile & Settings", icon: Settings },
];

export default function Sidebar({ open, onClose, engine }) {
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-navy-950/70 backdrop-blur-sm lg:hidden"
          onClick={onClose}
          aria-hidden
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-white/[0.06] bg-navy-900/95 px-4 py-6 backdrop-blur transition-transform duration-300 lg:static lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="mb-8 flex items-center justify-between px-2">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-sky-500 shadow-glow">
              <Sparkles size={19} className="text-white" />
            </span>
            <div>
              <p className="text-sm font-bold tracking-wide text-white">CareerPilot AI</p>
              <p className="text-[11px] text-slate-500">Career &amp; placement copilot</p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="btn-ghost p-2 lg:hidden">
            <X size={18} />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto no-scrollbar">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-gradient-to-r from-brand-600/25 to-transparent text-white shadow-[inset_2px_0_0_0_#8B5CF6]"
                    : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-100"
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-6 rounded-xl border border-white/[0.06] bg-white/[0.03] p-3.5">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-300">
            <span
              className={`h-2 w-2 rounded-full ${
                engine === "gemini+adk" ? "bg-emerald-400" : "bg-amber-400"
              }`}
            />
            {engine === "gemini+adk" ? "Gemini + ADK online" : "Deterministic engine"}
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
            {engine === "gemini+adk"
              ? "The coordinator can delegate to Gemini-powered specialists."
              : "All scores and plans are computed."}
          </p>
        </div>
      </aside>
    </>
  );
}
