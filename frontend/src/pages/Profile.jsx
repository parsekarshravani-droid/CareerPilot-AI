import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, KeyRound, ShieldAlert, UserRound } from "lucide-react";

import {
  Badge,
  ConfirmDialog,
  Field,
  Notice,
  PageHeader,
  Panel,
  Spinner,
} from "../components/ui.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api } from "../services/api.js";
import { formatDateTime } from "../utils/format.js";

export default function Profile() {
  const { user, setUser, logout } = useAuth();
  const navigate = useNavigate();
  const { data: logs, reload: reloadLogs } = useAsync(() => api.get("/agents/logs?limit=20"), []);

  const [profile, setProfile] = useState({
    full_name: "",
    headline: "",
    location: "",
    target_role: "",
    phone: "",
  });
  const [passwords, setPasswords] = useState({ current_password: "", new_password: "" });
  const [deleteForm, setDeleteForm] = useState({ open: false, password: "", confirm: "" });
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (user) {
      setProfile({
        full_name: user.full_name || "",
        headline: user.headline || "",
        location: user.location || "",
        target_role: user.target_role || "",
        phone: user.phone || "",
      });
    }
  }, [user]);

  const updateProfile = (field) => (event) =>
    setProfile((current) => ({ ...current, [field]: event.target.value }));

  const saveProfile = async (event) => {
    event.preventDefault();
    setError("");
    setBusy("profile");
    try {
      const response = await api.patch("/auth/profile", profile);
      setUser(response.user);
      setNotice("Profile updated.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  };

  const changePassword = async (event) => {
    event.preventDefault();
    setError("");
    setBusy("password");
    try {
      await api.post("/auth/password", passwords);
      setPasswords({ current_password: "", new_password: "" });
      setNotice("Password changed.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  };

  const deleteAccount = async () => {
    setError("");
    setBusy("delete");
    try {
      await api.del("/auth/account", {
        body: JSON.stringify({
          confirm: "DELETE",
          password: deleteForm.password,
        }),
      });
      logout();
      navigate("/login", { replace: true });
    } catch (err) {
      setError(err.message);
      setBusy("");
      setDeleteForm((current) => ({ ...current, open: false }));
    }
  };

  return (
    <div className="animate-fade-up space-y-6">
      <PageHeader
        eyebrow="Account"
        title="Profile & Settings"
        subtitle="Your details, security and recent agent activity."
      />

      <Notice message={error} onDismiss={() => setError("")} />
      <Notice type="success" message={notice} onDismiss={() => setNotice("")} />

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Profile" subtitle="Used to personalise recommendations.">
          <form onSubmit={saveProfile} className="space-y-3">
            <Field label="Full name">
              <input required className="input" value={profile.full_name} onChange={updateProfile("full_name")} />
            </Field>
            <Field label="Headline">
              <input className="input" placeholder="Final-year CS student | Python & ML" value={profile.headline} onChange={updateProfile("headline")} />
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Location">
                <input className="input" value={profile.location} onChange={updateProfile("location")} />
              </Field>
              <Field label="Target role">
                <input className="input" value={profile.target_role} onChange={updateProfile("target_role")} />
              </Field>
            </div>
            <Field label="Phone">
              <input className="input" value={profile.phone} onChange={updateProfile("phone")} />
            </Field>
            <button type="submit" className="btn-primary" disabled={busy === "profile"}>
              {busy === "profile" ? <Spinner className="text-white" /> : <UserRound size={15} />}
              Save profile
            </button>
          </form>
        </Panel>

        <Panel title="Security" subtitle="Passwords use PBKDF2 hashing with a per-user salt.">
          <form onSubmit={changePassword} className="space-y-3">
            <Field label="Current password">
              <input
                type="password"
                required
                className="input"
                value={passwords.current_password}
                onChange={(event) =>
                  setPasswords((current) => ({ ...current, current_password: event.target.value }))
                }
              />
            </Field>
            <Field label="New password" hint="Minimum 8 characters.">
              <input
                type="password"
                required
                minLength={8}
                className="input"
                value={passwords.new_password}
                onChange={(event) =>
                  setPasswords((current) => ({ ...current, new_password: event.target.value }))
                }
              />
            </Field>
            <button type="submit" className="btn-secondary" disabled={busy === "password"}>
              {busy === "password" ? <Spinner /> : <KeyRound size={15} />}
              Update password
            </button>
          </form>

          <div className="mt-6 rounded-xl border border-rose-500/20 bg-rose-500/[0.06] p-4">
            <p className="flex items-center gap-2 text-sm font-semibold text-rose-200">
              <ShieldAlert size={16} /> Danger zone
            </p>
            <p className="mt-1 text-xs text-rose-200/70">
              Deleting your account removes your resumes, matches, roadmaps, interviews and
              applications. This cannot be undone.
            </p>
            <button
              type="button"
              className="btn-danger mt-3"
              onClick={() => setDeleteForm({ open: true, password: "", confirm: "" })}
            >
              Delete my account
            </button>
          </div>
        </Panel>
      </div>

      <Panel
        title="Recent agent activity"
        subtitle="Every agent run is logged with its mode."
        actions={
          <button type="button" className="btn-ghost text-xs" onClick={reloadLogs}>
            <Activity size={13} /> Refresh
          </button>
        }
      >
        {logs?.logs?.length ? (
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Agent</th>
                  <th>Action</th>
                  <th>Mode</th>
                  <th>Status</th>
                  <th>Took</th>
                  <th>When</th>
                </tr>
              </thead>
              <tbody>
                {logs.logs.map((log) => (
                  <tr key={log.id}>
                    <td className="font-medium text-slate-200">{log.agent_name}</td>
                    <td>{log.action}</td>
                    <td>
                      <Badge tone={log.mode === "llm" ? "Interview" : "Saved"}>{log.mode}</Badge>
                    </td>
                    <td>{log.status}</td>
                    <td>{log.duration_ms} ms</td>
                    <td>{formatDateTime(log.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-slate-500">No agent runs recorded yet.</p>
        )}
      </Panel>

      <ConfirmDialog
        open={deleteForm.open}
        title="Permanently delete your account?"
        description="All career data and uploaded files will be deleted. Type DELETE and confirm your password."
        confirmLabel="Delete everything"
        busy={busy === "delete"}
        onCancel={() => setDeleteForm({ open: false, password: "", confirm: "" })}
        onConfirm={deleteAccount}
      />
    </div>
  );
}
