import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Sparkles } from "lucide-react";

import { useAuth } from "../context/AuthContext.jsx";
import { Notice, Spinner } from "../components/ui.jsx";

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    target_role: "",
  });
  const [error, setError] = useState("");
  const [details, setDetails] = useState([]);
  const [busy, setBusy] = useState(false);

  const update = (field) => (event) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setDetails([]);
    setBusy(true);
    try {
      await register({
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        password: form.password,
        target_role: form.target_role.trim() || null,
      });
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.message || "Could not create the account");
      setDetails(err.details || []);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center px-5 py-12">
      <div className="w-full max-w-md animate-fade-up">
        <div className="mb-7 flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-sky-500 shadow-glow">
            <Sparkles size={20} className="text-white" />
          </span>
          <div>
            <p className="font-bold text-white">CareerPilot AI</p>
            <p className="text-xs text-slate-500">Create your placement workspace</p>
          </div>
        </div>

        <div className="panel">
          <h1 className="text-2xl font-bold text-white">Create an account</h1>
          <p className="mt-1 text-sm text-slate-400">
            Free, private and ready in seconds. Your resume stays in private storage.
          </p>

          <div className="mt-5">
            <Notice message={error} onDismiss={() => setError("")} />
            {details.length > 0 && (
              <ul className="mb-4 space-y-1 text-xs text-rose-300">
                {details.map((item) => (
                  <li key={`${item.field}-${item.message}`}>
                    {item.field}: {item.message}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <form onSubmit={submit} className="space-y-4">
            <label className="block">
              <span className="label">Full name</span>
              <input
                required
                minLength={2}
                className="input"
                placeholder="Priya Sharma"
                value={form.full_name}
                onChange={update("full_name")}
              />
            </label>
            <label className="block">
              <span className="label">Email</span>
              <input
                type="email"
                required
                className="input"
                placeholder="you@example.com"
                value={form.email}
                onChange={update("email")}
              />
            </label>
            <label className="block">
              <span className="label">Password</span>
              <input
                type="password"
                required
                minLength={8}
                className="input"
                placeholder="At least 8 characters"
                value={form.password}
                onChange={update("password")}
              />
            </label>
            <label className="block">
              <span className="label">Target role (optional)</span>
              <input
                className="input"
                placeholder="Python Developer"
                value={form.target_role}
                onChange={update("target_role")}
              />
            </label>

            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? <Spinner className="text-white" /> : <ArrowRight size={16} />}
              Create account
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-slate-400">
            Already have an account?{" "}
            <Link to="/login" className="font-semibold text-brand-300 hover:text-brand-200">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
