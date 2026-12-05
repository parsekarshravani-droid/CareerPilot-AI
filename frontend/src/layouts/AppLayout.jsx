import { useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, LogOut, Menu, Sparkles, UserCircle2 } from "lucide-react";

import Sidebar from "../components/Sidebar.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { api } from "../services/api.js";

const TITLES = {
  "/": "Career Dashboard",
  "/resume": "Resume Analyzer",
  "/jobs": "Job Matching",
  "/skills": "Skill Gap Analysis",
  "/interview": "Interview Preparation",
  "/applications": "Application Tracker",
  "/profile": "Profile & Settings",
};

export default function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [engine, setEngine] = useState("deterministic");

  useEffect(() => {
    api
      .get("/health")
      .then((data) => setEngine(data.agents))
      .catch(() => setEngine("deterministic"));
  }, []);

  useEffect(() => {
    setSidebarOpen(false);
    setMenuOpen(false);
  }, [location.pathname]);

  const initials = (user?.full_name || "CP")
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <div className="flex min-h-screen">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} engine={engine} />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-white/[0.06] bg-navy-950/80 backdrop-blur">
          <div className="flex items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                className="btn-ghost p-2 lg:hidden"
                aria-label="Open navigation"
              >
                <Menu size={20} />
              </button>
              <div>
                <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-brand-300">
                  CareerPilot AI
                </p>
                <h1 className="text-sm font-semibold text-white sm:text-base">
                  {TITLES[location.pathname] || "CareerPilot AI"}
                </h1>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <Link
                to="/jobs"
                className="hidden items-center gap-2 rounded-xl border border-brand-500/30 bg-brand-500/10 px-3 py-2 text-xs font-semibold text-brand-200 transition hover:bg-brand-500/20 sm:flex"
              >
                <Sparkles size={14} />
                Match a job
              </Link>

              <div className="relative">
                <button
                  type="button"
                  onClick={() => setMenuOpen((value) => !value)}
                  className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-2.5 py-2 text-left transition hover:bg-white/[0.08]"
                >
                  <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-brand-600 to-sky-500 text-[11px] font-bold text-white">
                    {initials}
                  </span>
                  <span className="hidden max-w-[10rem] truncate text-xs font-medium text-slate-200 sm:block">
                    {user?.full_name || "You"}
                  </span>
                  <ChevronDown size={14} className="text-slate-500" />
                </button>

                {menuOpen && (
                  <div className="absolute right-0 mt-2 w-52 animate-fade-up rounded-xl border border-white/10 bg-navy-850 p-1.5 shadow-panel">
                    <div className="px-3 py-2">
                      <p className="truncate text-sm font-medium text-white">{user?.full_name}</p>
                      <p className="truncate text-xs text-slate-500">{user?.email}</p>
                    </div>
                    <div className="my-1 h-px bg-white/[0.06]" />
                    <Link
                      to="/profile"
                      className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-slate-300 hover:bg-white/5"
                    >
                      <UserCircle2 size={16} /> Profile &amp; settings
                    </Link>
                    <button
                      type="button"
                      onClick={() => {
                        logout();
                        navigate("/login");
                      }}
                      className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-rose-300 hover:bg-rose-500/10"
                    >
                      <LogOut size={16} /> Sign out
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>

        <footer className="border-t border-white/[0.05] px-6 py-4 text-center text-xs text-slate-600">
          © 2026 CareerPilot AI. Designed & Developed by <strong>Shravani Parsekar</strong>.
        </footer>
      </div>
    </div>
  );
}
