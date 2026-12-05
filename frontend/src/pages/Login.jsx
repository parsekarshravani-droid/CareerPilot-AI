import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, BrainCircuit, Sparkles, Target } from "lucide-react";

import { useAuth } from "../context/AuthContext.jsx";
import { Notice, Spinner } from "../components/ui.jsx";

const FEATURES = [
  { icon: BrainCircuit, text: "Five specialist agents coordinated by ADK" },
  { icon: Target, text: "Explainable match scores — never invented percentages" },
  { icon: Sparkles, text: "Roadmaps, mock interviews and a live application pipeline" },
];

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState(location.state?.email || "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(email.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.message || "Could not sign in");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="relative hidden flex-col justify-between overflow-hidden border-r border-white/[0.06] p-12 lg:flex">
        <div
          className="pointer-events-none absolute -left-32 top-0 h-96 w-96 rounded-full bg-brand-600/20 blur-3xl"
          aria-hidden
        />
        <div className="relative flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-sky-500 shadow-glow">
            <Sparkles size={20} className="text-white" />
          </span>
          <div>
            <p className="font-bold text-white">CareerPilot AI</p>
            <p className="text-xs text-slate-500">Your intelligent career assistant</p>
          </div>
        </div>

        <div className="relative max-w-md">
          <h1 className="text-4xl font-extrabold leading-tight text-white">
            From resume to <span className="text-gradient">offer letter</span>, with an agent team
            behind you.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-400">
            Upload a resume, paste a job description, and get structured analysis, compatibility
            scoring, skill-gap roadmaps, mock interviews and application tracking.
          </p>
          <ul className="mt-8 space-y-3">
            {FEATURES.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-sm text-slate-300">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-500/10 text-brand-300">
                  <Icon size={16} />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>

        <p className="relative text-xs text-slate-600">
          Built with Flask, PostgreSQL, React and Google Agent Development Kit.
        </p>
      </div>

      <div className="flex items-center justify-center px-5 py-12 sm:px-10">
        <div className="w-full max-w-sm animate-fade-up">
          <div className="mb-8 lg:hidden">
            <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-sky-500">
              <Sparkles size={20} className="text-white" />
            </span>
            <h1 className="text-2xl font-bold text-white">CareerPilot AI</h1>
          </div>

          <h2 className="text-2xl font-bold text-white">Welcome back</h2>
          <p className="mt-1.5 text-sm text-slate-400">
            Sign in to continue building your career plan.
          </p>

          <div className="mt-6">
            <Notice message={error} onDismiss={() => setError("")} />
          </div>

          <form onSubmit={submit} className="space-y-4">
            <label className="block">
              <span className="label">Email</span>
              <input
                type="email"
                required
                autoComplete="email"
                className="input"
                placeholder="you@example.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </label>
            <label className="block">
              <span className="label">Password</span>
              <input
                type="password"
                required
                autoComplete="current-password"
                className="input"
                placeholder="••••••••"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>

            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? <Spinner className="text-white" /> : <ArrowRight size={16} />}
              Sign in
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-400">
            New here?{" "}
            <Link to="/register" className="font-semibold text-brand-300 hover:text-brand-200">
              Create an account
            </Link>
          </p>

          <div className="mt-8 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Demo account
            </p>
            <p className="mt-1.5 text-sm text-slate-300">demo@careerpilot.ai</p>
            <p className="text-sm text-slate-300">DemoPass123</p>
            <p className="mt-1 text-[11px] text-slate-500">
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
