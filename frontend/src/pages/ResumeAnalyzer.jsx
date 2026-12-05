import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  BadgeCheck,
  Briefcase,
  FileText,
  GraduationCap,
  Lightbulb,
  Mail,
  MapPin,
  Phone,
  RefreshCw,
  Star,
  Trash2,
  Upload,
} from "lucide-react";

import {
  Badge,
  ConfirmDialog,
  EmptyState,
  Notice,
  PageHeader,
  Panel,
  ScoreRing,
  Skeleton,
  SkillChip,
  Spinner,
} from "../components/ui.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api, subscribeToTask } from "../services/api.js";
import { formatDate } from "../utils/format.js";

export default function ResumeAnalyzer() {
  const { data, loading, error, reload } = useAsync(() => api.get("/resume/analysis"), []);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(null);
  const [notice, setNotice] = useState({ type: "error", message: "" });
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [busyDelete, setBusyDelete] = useState(false);
  const fileRef = useRef(null);
  const unsubscribeRef = useRef(null);

  useEffect(() => () => unsubscribeRef.current?.(), []);

  const latest = data?.latest;
  const analysis = latest?.analysis;

  const upload = async (file) => {
    if (!file) return;
    setNotice({ type: "error", message: "" });
    setUploading(true);
    setProgress({ progress: 5, message: "Uploading resume" });
    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await api.upload("/resume/upload", formData);
      unsubscribeRef.current?.();
      unsubscribeRef.current = subscribeToTask(response.task_id, {
        onProgress: (event) => setProgress(event),
        onDone: () => {
          setUploading(false);
          setProgress(null);
          setNotice({ type: "success", message: "Resume analysed successfully." });
          reload();
        },
        onFailed: () => {
          setUploading(false);
          setProgress(null);
          setNotice({
            type: "error",
            message: "Analysis failed. Check the file is a text-based PDF or DOCX.",
          });
          reload();
        },
      });
    } catch (err) {
      setUploading(false);
      setProgress(null);
      setNotice({ type: "error", message: err.message });
    }
  };

  const deleteResume = async () => {
    if (!deleteTarget) return;
    setBusyDelete(true);
    try {
      await api.del(`/resume/${deleteTarget.id}`);
      setDeleteTarget(null);
      setNotice({ type: "success", message: "Resume deleted." });
      reload();
    } catch (err) {
      setNotice({ type: "error", message: err.message });
    } finally {
      setBusyDelete(false);
    }
  };

  const makePrimary = async (id) => {
    try {
      await api.post(`/resume/${id}/primary`);
      reload();
    } catch (err) {
      setNotice({ type: "error", message: err.message });
    }
  };

  const reanalyse = async (id) => {
    setUploading(true);
    setProgress({ progress: 5, message: "Queued" });
    try {
      const response = await api.post(`/resume/${id}/reanalyze`);
      unsubscribeRef.current?.();
      unsubscribeRef.current = subscribeToTask(response.task_id, {
        onProgress: (event) => setProgress(event),
        onDone: () => {
          setUploading(false);
          setProgress(null);
          reload();
        },
        onFailed: () => {
          setUploading(false);
          setProgress(null);
          reload();
        },
      });
    } catch (err) {
      setUploading(false);
      setProgress(null);
      setNotice({ type: "error", message: err.message });
    }
  };

  return (
    <div className="animate-fade-up space-y-6">
      <PageHeader
        eyebrow="Resume Analyst agent"
        title="Resume Analyzer"
        subtitle="Facts are extracted from the document first, then validated by the agent. Nothing is invented."
        actions={
          <button
            type="button"
            className="btn-primary"
            onClick={() => fileRef.current?.click()}
            disabled={uploading}
          >
            {uploading ? <Spinner className="text-white" /> : <Upload size={16} />}
            Upload resume
          </button>
        }
      />

      <input
        ref={fileRef}
        type="file"
        accept=".pdf,.docx"
        className="hidden"
        onChange={(event) => {
          upload(event.target.files?.[0]);
          event.target.value = "";
        }}
      />

      <Notice
        type={notice.type}
        message={notice.message}
        onDismiss={() => setNotice({ type: "error", message: "" })}
      />
      <Notice message={error} />

      {(uploading || progress) && (
        <Panel className="border-brand-500/30">
          <div className="flex items-center justify-between text-sm">
            <span className="flex items-center gap-2 font-medium text-slate-200">
              <Spinner /> {progress?.message || "Working…"}
            </span>
            <span className="text-brand-300">{progress?.progress || 0}%</span>
          </div>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/[0.07]">
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-500 to-sky-400 transition-all duration-500"
              style={{ width: `${progress?.progress || 0}%` }}
            />
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Running in a background worker · progress streamed over Server-Sent Events.
          </p>
        </Panel>
      )}

      {loading && !data && <Skeleton className="h-72" />}

      {!loading && !latest && (
        <EmptyState
          icon={FileText}
          title="Upload your first resume"
          description="PDF or DOCX, up to 5 MB. It is stored privately and only you can access it."
          action={
            <button type="button" className="btn-primary" onClick={() => fileRef.current?.click()}>
              <Upload size={16} /> Choose file
            </button>
          }
        />
      )}

      {latest && !analysis && (
        <Panel className="flex items-center gap-3">
          <AlertTriangle className="text-amber-300" size={20} />
          <div>
            <p className="text-sm font-medium text-white">
              {latest.status === "failed" ? "Analysis failed" : "Analysis in progress"}
            </p>
            <p className="text-xs text-slate-500">
              {latest.error_message || `Status: ${latest.status}`}
            </p>
          </div>
          <button
            type="button"
            className="btn-secondary ml-auto"
            onClick={() => reanalyse(latest.id)}
          >
            <RefreshCw size={14} /> Retry
          </button>
        </Panel>
      )}

      {analysis && (
        <>
          <div className="grid gap-5 xl:grid-cols-3">
            <Panel className="xl:col-span-2">
              <div className="flex flex-col gap-5 sm:flex-row sm:items-start">
                <ScoreRing score={analysis.resume_score} size={120} label="Resume" />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-xl font-bold text-white">
                      {analysis.full_name || latest.original_filename}
                    </h2>
                    <Badge tone={latest.status === "ready" ? "Offer" : "Assessment"}>
                      {analysis.analysis_mode === "llm+deterministic" ? "Gemini + rules" : "Deterministic"}
                    </Badge>
                    {latest.is_primary && <Badge tone="Interview">Primary</Badge>}
                  </div>
                  <p className="mt-1 text-sm text-brand-300">{analysis.headline}</p>
                  <p className="mt-3 text-sm leading-relaxed text-slate-400">
                    {analysis.summary || "No summary section detected in this resume."}
                  </p>

                  <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-slate-400">
                    {analysis.email && (
                      <span className="flex items-center gap-1.5">
                        <Mail size={13} /> {analysis.email}
                      </span>
                    )}
                    {analysis.phone && (
                      <span className="flex items-center gap-1.5">
                        <Phone size={13} /> {analysis.phone}
                      </span>
                    )}
                    {analysis.location && (
                      <span className="flex items-center gap-1.5">
                        <MapPin size={13} /> {analysis.location}
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <div className="mt-6">
                <p className="label">Technical skills detected</p>
                <div className="flex flex-wrap gap-1.5">
                  {(analysis.technical_skills || []).map((skill) => (
                    <span key={skill} className="chip">
                      {skill}
                    </span>
                  ))}
                  {!analysis.technical_skills?.length && (
                    <span className="text-sm text-slate-500">No skills detected.</span>
                  )}
                </div>
              </div>

              {analysis.soft_skills?.length > 0 && (
                <div className="mt-4">
                  <p className="label">Soft skills</p>
                  <div className="flex flex-wrap gap-1.5">
                    {analysis.soft_skills.map((skill) => (
                      <span key={skill} className="chip">
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </Panel>

            <Panel title="Resume health" subtitle="Gaps found in the document.">
              {analysis.missing_sections?.length ? (
                <div className="space-y-2">
                  {analysis.missing_sections.map((section) => (
                    <div
                      key={section}
                      className="flex items-center gap-2 rounded-lg border border-rose-500/20 bg-rose-500/[0.06] px-3 py-2 text-xs text-rose-200"
                    >
                      <AlertTriangle size={13} /> Missing: {section}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/[0.06] px-3 py-2 text-xs text-emerald-200">
                  <BadgeCheck size={14} /> All standard sections detected.
                </p>
              )}

              <div className="mt-5 space-y-2">
                {(analysis.strengths || []).slice(0, 4).map((strength) => (
                  <p key={strength} className="flex gap-2 text-xs text-slate-300">
                    <Star size={13} className="mt-0.5 shrink-0 text-emerald-300" /> {strength}
                  </p>
                ))}
              </div>
            </Panel>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Panel title="Improvement suggestions" subtitle="Ordered by impact.">
              <ol className="space-y-2.5">
                {(analysis.improvement_suggestions || []).map((suggestion, index) => (
                  <li key={suggestion} className="flex gap-3 text-sm text-slate-300">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-brand-500/15 text-xs font-semibold text-brand-200">
                      {index + 1}
                    </span>
                    {suggestion}
                  </li>
                ))}
              </ol>
            </Panel>

            <Panel title="Extracted details" subtitle="Exactly what the parser found.">
              <div className="space-y-4">
                <div>
                  <p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <GraduationCap size={14} /> Education
                  </p>
                  {(analysis.education || []).length ? (
                    analysis.education.map((item, index) => (
                      <div key={index} className="mb-2 text-sm text-slate-300">
                        <p className="font-medium text-slate-200">{item.degree}</p>
                        <p className="text-xs text-slate-500">
                          {[item.institution, item.start_year && `${item.start_year}–${item.end_year}`, item.grade]
                            .filter(Boolean)
                            .join(" · ")}
                        </p>
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-slate-500">No education section detected.</p>
                  )}
                </div>

                <div>
                  <p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <Briefcase size={14} /> Experience
                  </p>
                  {(analysis.experience || []).length ? (
                    analysis.experience.map((item, index) => (
                      <div key={index} className="mb-2 text-sm text-slate-300">
                        <p className="font-medium text-slate-200">
                          {item.title} {item.company ? `· ${item.company}` : ""}
                        </p>
                        <p className="text-xs text-slate-500">
                          {[item.start_date, item.end_date].filter(Boolean).join(" – ")}
                        </p>
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-slate-500">No experience section detected.</p>
                  )}
                </div>

                <div>
                  <p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <Lightbulb size={14} /> Projects
                  </p>
                  {(analysis.projects || []).length ? (
                    analysis.projects.map((project, index) => (
                      <div key={index} className="mb-2 text-sm text-slate-300">
                        <p className="font-medium text-slate-200">{project.name}</p>
                        <p className="text-xs text-slate-500">{project.description}</p>
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-slate-500">No projects detected.</p>
                  )}
                </div>
              </div>
            </Panel>
          </div>
        </>
      )}

      {data?.resumes?.length > 0 && (
        <Panel title="Resume history" subtitle="Only you can access these files.">
          <div className="space-y-2">
            {data.resumes.map((resume) => (
              <div
                key={resume.id}
                className="flex flex-col gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-500/10 text-brand-300">
                    <FileText size={16} />
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-200">
                      {resume.original_filename}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatDate(resume.created_at)} · {resume.status} · score{" "}
                      {resume.resume_score ?? "—"}
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {!resume.is_primary && (
                    <button
                      type="button"
                      className="btn-ghost text-xs"
                      onClick={() => makePrimary(resume.id)}
                    >
                      <Star size={13} /> Make primary
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn-ghost text-xs"
                    onClick={() => reanalyse(resume.id)}
                  >
                    <RefreshCw size={13} /> Re-analyse
                  </button>
                  <button
                    type="button"
                    className="btn-ghost text-xs text-rose-300 hover:bg-rose-500/10"
                    onClick={() => setDeleteTarget(resume)}
                  >
                    <Trash2 size={13} /> Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete this resume?"
        description="The stored file, its analysis and any matches that used it will be removed. This cannot be undone."
        confirmLabel="Delete resume"
        busy={busyDelete}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={deleteResume}
      />
    </div>
  );
}
