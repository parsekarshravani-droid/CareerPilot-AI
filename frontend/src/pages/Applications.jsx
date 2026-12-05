import { useState } from "react";
import {
  CalendarClock,
  KanbanSquare,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";

import {
  Badge,
  ConfirmDialog,
  EmptyState,
  Field,
  Modal,
  Notice,
  PageHeader,
  Panel,
  Spinner,
  StatCard,
} from "../components/ui.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api } from "../services/api.js";
import { formatDate, formatDateTime } from "../utils/format.js";

const STATUSES = ["Saved", "Applied", "Assessment", "Interview", "Offer", "Rejected"];
const COLUMN_ACCENTS = {
  Saved: "border-t-slate-500/60",
  Applied: "border-t-sky-500/60",
  Assessment: "border-t-amber-500/60",
  Interview: "border-t-brand-500/70",
  Offer: "border-t-emerald-500/60",
  Rejected: "border-t-rose-500/60",
};
const TRANSITIONS = {
  Saved: ["Applied", "Rejected"],
  Applied: ["Assessment", "Interview", "Rejected"],
  Assessment: ["Interview", "Rejected"],
  Interview: ["Offer", "Rejected"],
  Offer: ["Rejected"],
  Rejected: ["Applied"],
};
const CONSEQUENTIAL = new Set(["Offer", "Rejected"]);

const EMPTY_FORM = {
  company: "",
  role: "",
  status: "Saved",
  location: "",
  salary: "",
  applied_date: "",
  interview_date: "",
  follow_up_date: "",
  notes: "",
};

export default function Applications() {
  const { data, loading, reload } = useAsync(() => api.get("/applications"), []);
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pendingMove, setPendingMove] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const applications = (data?.applications || []).filter((application) => {
    if (!search.trim()) return true;
    const query = search.toLowerCase();
    return (
      application.company.toLowerCase().includes(query) ||
      application.role.toLowerCase().includes(query)
    );
  });
  const stats = data?.stats;

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (application) => {
    setEditing(application);
    setForm({
      company: application.company,
      role: application.role,
      status: application.status,
      location: application.location || "",
      salary: application.salary || "",
      applied_date: application.applied_date || "",
      interview_date: application.interview_date
        ? application.interview_date.slice(0, 16)
        : "",
      follow_up_date: application.follow_up_date || "",
      notes: application.notes || "",
    });
    setModalOpen(true);
  };

  const update = (field) => (event) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    const payload = {
      company: form.company.trim(),
      role: form.role.trim(),
      location: form.location,
      salary: form.salary,
      applied_date: form.applied_date || null,
      interview_date: form.interview_date || null,
      follow_up_date: form.follow_up_date || null,
      notes: form.notes,
    };
    try {
      if (editing) {
        await api.patch(`/applications/${editing.id}`, payload);
        setNotice("Application updated.");
      } else {
        await api.post("/applications", { ...payload, status: form.status });
        setNotice("Application added.");
      }
      setModalOpen(false);
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const move = async (application, status) => {
    setError("");
    try {
      await api.patch(`/applications/${application.id}?confirm=true`, { status });
      setNotice(`${application.company} moved to ${status}.`);
      setPendingMove(null);
      reload();
    } catch (err) {
      setError(err.message);
      setPendingMove(null);
    }
  };

  const handleMove = (application, status) => {
    if (!status) return;
    if (CONSEQUENTIAL.has(status)) {
      setPendingMove({ application, status });
      return;
    }
    move(application, status);
  };

  const remove = async () => {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await api.del(`/applications/${deleteTarget.id}?confirm=true`);
      setDeleteTarget(null);
      setNotice("Application deleted.");
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="animate-fade-up space-y-6">
      <PageHeader
        eyebrow="Application Tracking agent"
        title="Application Tracker"
        subtitle="Every status change is validated server-side; offer and rejection moves need explicit confirmation."
        actions={
          <button type="button" className="btn-primary" onClick={openCreate}>
            <Plus size={16} /> Add application
          </button>
        }
      />

      <Notice message={error} onDismiss={() => setError("")} />
      <Notice type="success" message={notice} onDismiss={() => setNotice("")} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={KanbanSquare} label="Tracked" value={stats?.total ?? 0} />
        <StatCard
          icon={CalendarClock}
          label="Upcoming interviews"
          value={stats?.upcoming_interviews?.length ?? 0}
          tone="brand"
        />
        <StatCard
          label="Interview rate"
          value={stats ? `${stats.interview_rate}%` : "—"}
          tone="amber"
        />
        <StatCard
          label="Offer rate"
          value={stats ? `${stats.offer_rate}%` : "—"}
          tone="emerald"
        />
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-xs">
          <Search
            size={15}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"
          />
          <input
            className="input pl-9"
            placeholder="Search company or role"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
        <p className="text-xs text-slate-500">
          {applications.length} application(s) shown · {stats?.follow_ups?.length || 0} follow-up(s) due
        </p>
      </div>

      {loading ? (
        <Panel>
          <Spinner />
        </Panel>
      ) : applications.length === 0 ? (
        <EmptyState
          icon={KanbanSquare}
          title="No applications yet"
          description="Add your first application and move it through Saved → Applied → Interview → Offer."
          action={
            <button type="button" className="btn-primary" onClick={openCreate}>
              <Plus size={16} /> Add application
            </button>
          }
        />
      ) : (
        <div className="flex gap-4 overflow-x-auto pb-4">
          {STATUSES.map((status) => {
            const column = applications.filter((application) => application.status === status);
            return (
              <div
                key={status}
                className={`min-w-[248px] flex-1 rounded-2xl border border-white/[0.06] border-t-2 bg-navy-900/40 p-3 ${COLUMN_ACCENTS[status]}`}
              >
                <div className="mb-3 flex items-center justify-between px-1">
                  <span className="text-sm font-semibold text-slate-200">{status}</span>
                  <span className="rounded-md bg-white/[0.06] px-1.5 py-0.5 text-xs text-slate-400">
                    {column.length}
                  </span>
                </div>
                <div className="space-y-2">
                  {column.map((application) => (
                    <div
                      key={application.id}
                      className="rounded-xl border border-white/[0.06] bg-navy-850/80 p-3 transition hover:border-brand-500/30"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-white">
                            {application.company}
                          </p>
                          <p className="truncate text-xs text-slate-400">{application.role}</p>
                        </div>
                        <button
                          type="button"
                          className="text-slate-500 hover:text-slate-200"
                          onClick={() => openEdit(application)}
                          aria-label="Edit application"
                        >
                          <Pencil size={13} />
                        </button>
                      </div>

                      <div className="mt-2 flex flex-wrap gap-1">
                        <Badge tone={application.status}>{application.status}</Badge>
                        {application.interview_date && (
                          <span className="chip">
                            <CalendarClock size={11} />
                            {formatDateTime(application.interview_date)}
                          </span>
                        )}
                      </div>

                      {application.notes && (
                        <p className="mt-2 line-clamp-2 text-[11px] leading-relaxed text-slate-500">
                          {application.notes}
                        </p>
                      )}

                      <div className="mt-2 flex items-center justify-between gap-2">
                        <select
                          className="w-full rounded-lg border border-white/10 bg-navy-900 px-2 py-1 text-[11px] text-slate-300"
                          value=""
                          onChange={(event) => handleMove(application, event.target.value)}
                        >
                          <option value="">Move to…</option>
                          {(TRANSITIONS[application.status] || []).map((next) => (
                            <option key={next} value={next}>
                              {next}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          className="text-slate-500 hover:text-rose-300"
                          onClick={() => setDeleteTarget(application)}
                          aria-label="Delete application"
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </div>
                  ))}
                  {!column.length && (
                    <p className="rounded-lg border border-dashed border-white/10 px-2 py-4 text-center text-[11px] text-slate-600">
                      Empty
                    </p>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <Modal
        open={modalOpen}
        title={editing ? "Edit application" : "Add application"}
        description={
          editing
            ? "Status changes use the Move menu so transitions stay valid."
            : "Track a company and role you are pursuing."
        }
        onClose={() => setModalOpen(false)}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </button>
            <button type="submit" form="application-form" className="btn-primary" disabled={busy}>
              {busy && <Spinner className="text-white" />}
              {editing ? "Save changes" : "Add application"}
            </button>
          </>
        }
      >
        <form id="application-form" onSubmit={submit} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Company">
              <input required className="input" value={form.company} onChange={update("company")} />
            </Field>
            <Field label="Role">
              <input required className="input" value={form.role} onChange={update("role")} />
            </Field>
          </div>
          {!editing && (
            <Field label="Initial status">
              <select className="input" value={form.status} onChange={update("status")}>
                {STATUSES.map((status) => (
                  <option key={status} value={status}>
                    {status}
                  </option>
                ))}
              </select>
            </Field>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Location">
              <input className="input" value={form.location} onChange={update("location")} />
            </Field>
            <Field label="Salary">
              <input className="input" value={form.salary} onChange={update("salary")} />
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Applied">
              <input
                type="date"
                className="input"
                value={form.applied_date}
                onChange={update("applied_date")}
              />
            </Field>
            <Field label="Interview">
              <input
                type="datetime-local"
                className="input"
                value={form.interview_date}
                onChange={update("interview_date")}
              />
            </Field>
            <Field label="Follow-up">
              <input
                type="date"
                className="input"
                value={form.follow_up_date}
                onChange={update("follow_up_date")}
              />
            </Field>
          </div>
          <Field label="Notes">
            <textarea rows={3} className="input resize-y" value={form.notes} onChange={update("notes")} />
          </Field>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(pendingMove)}
        title={`Move to ${pendingMove?.status || ""}?`}
        description={
          pendingMove
            ? `${pendingMove.application.company} — ${pendingMove.application.role}. This is a consequential stage change and will be recorded.`
            : ""
        }
        confirmLabel={pendingMove?.status === "Offer" ? "Mark as offer" : "Confirm move"}
        tone={pendingMove?.status === "Offer" ? "primary" : "danger"}
        onCancel={() => setPendingMove(null)}
        onConfirm={() => pendingMove && move(pendingMove.application, pendingMove.status)}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete this application?"
        description="The application, its notes and its timeline will be permanently removed."
        confirmLabel="Delete"
        busy={busy}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={remove}
      />
    </div>
  );
}
