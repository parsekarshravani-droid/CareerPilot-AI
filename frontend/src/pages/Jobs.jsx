import { useState } from "react";
import {
  Bookmark,
  BriefcaseBusiness,
  Link2,
  MapPin,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react";

import {
  Badge,
  ConfirmDialog,
  EmptyState,
  Notice,
  PageHeader,
  Panel,
  ProgressBar,
  ScoreRing,
  SkillChip,
  Spinner,
} from "../components/ui.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api } from "../services/api.js";

const EMPTY_FORM = {
  title: "",
  company: "",
  location: "",
  job_type: "Internship",
  description: "",
};

export default function Jobs() {
  const { data, loading, reload } = useAsync(() => api.get("/jobs"), []);
  const [form, setForm] = useState(EMPTY_FORM);
  const [result, setResult] = useState(null);
  const [matching, setMatching] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [importUrl, setImportUrl] = useState("");
  const [importing, setImporting] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [busyDelete, setBusyDelete] = useState(false);

  const update = (field) => (event) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  const match = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");
    setMatching(true);
    try {
      const response = await api.post("/jobs/match", {
        title: form.title || undefined,
        company: form.company || undefined,
        location: form.location || undefined,
        job_type: form.job_type || undefined,
        description: form.description,
      });
      setResult(response);
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setMatching(false);
    }
  };

  const saveMatched = async () => {
    if (!result?.job) return;
    try {
      await api.post(`/jobs/${result.job.id}/save`);
      setNotice("Job saved to your board.");
      reload();
    } catch (err) {
      setError(err.message);
    }
  };

  const importFromUrl = async () => {
    if (!importUrl.trim()) return;
    setError("");
    setNotice("");
    setImporting(true);
    try {
      const response = await api.post("/jobs/import-url", { url: importUrl.trim() });
      setForm({
        title: response.job.title || "",
        company: response.job.company || "",
        location: response.job.location || "",
        job_type: response.job.job_type || "Full-time",
        description: response.job.description || "",
      });
      setNotice(response.notice || "Job imported. Review the text, then match it.");
      setImportUrl("");
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setImporting(false);
    }
  };

  const deleteJob = async () => {
    if (!deleteTarget) return;
    setBusyDelete(true);
    try {
      await api.del(`/jobs/${deleteTarget.id}`);
      setDeleteTarget(null);
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyDelete(false);
    }
  };

  const jobs = data?.jobs || [];

  return (
    <div className="animate-fade-up space-y-6">
      <PageHeader
        eyebrow="Job Matching agent"
        title="Job Matching"
        subtitle="Scores come from the deterministic engine: skills 55%, experience 15%, role fit 20%, location 10%."
      />

      <Notice message={error} onDismiss={() => setError("")} />
      <Notice type="success" message={notice} onDismiss={() => setNotice("")} />

      <div className="grid gap-5 xl:grid-cols-5">
        <Panel
          className="xl:col-span-3"
          title="Paste a job description"
          subtitle="Manual input or a permitted URL import."
        >
          <form onSubmit={match} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block">
                <span className="label">Job title</span>
                <input
                  className="input"
                  placeholder="Python Developer Intern"
                  value={form.title}
                  onChange={update("title")}
                />
              </label>
              <label className="block">
                <span className="label">Company</span>
                <input
                  className="input"
                  placeholder="FinEdge Technologies"
                  value={form.company}
                  onChange={update("company")}
                />
              </label>
              <label className="block">
                <span className="label">Location</span>
                <input
                  className="input"
                  placeholder="Mumbai, India"
                  value={form.location}
                  onChange={update("location")}
                />
              </label>
              <label className="block">
                <span className="label">Job type</span>
                <select className="input" value={form.job_type} onChange={update("job_type")}>
                  {["Internship", "Full-time", "Part-time", "Contract", "Freelance"].map((type) => (
                    <option key={type} value={type}>
                      {type}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="block">
              <span className="label">Job description</span>
              <textarea
                required
                minLength={20}
                rows={8}
                className="input resize-y"
                placeholder="Paste the full job description, including required skills…"
                value={form.description}
                onChange={update("description")}
              />
            </label>

            <div className="flex flex-wrap items-center gap-2">
              <button type="submit" className="btn-primary" disabled={matching}>
                {matching ? <Spinner className="text-white" /> : <Sparkles size={16} />}
                Calculate match
              </button>
              <button
                type="button"
                className="btn-ghost text-xs"
                onClick={() => setForm(EMPTY_FORM)}
              >
                Clear
              </button>
            </div>
          </form>

          <div className="mt-6 border-t border-white/[0.06] pt-4">
            <p className="label">Import from a job URL</p>
            <div className="flex flex-col gap-2 sm:flex-row">
              <div className="relative flex-1">
                <Link2
                  size={15}
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"
                />
                <input
                  className="input pl-9"
                  placeholder="https://company.com/careers/python-intern"
                  value={importUrl}
                  onChange={(event) => setImportUrl(event.target.value)}
                />
              </div>
              <button
                type="button"
                className="btn-secondary"
                onClick={importFromUrl}
                disabled={importing}
              >
                {importing ? <Spinner /> : <Wand2 size={15} />} Import
              </button>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Fetches one public page with SSRF protection. Respect site terms — no bulk scraping.
            </p>
          </div>
        </Panel>

        <div className="space-y-5 xl:col-span-2">
          {result ? (
            <Panel className="border-brand-500/30">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-brand-300">
                    Match result
                  </p>
                  <h3 className="mt-1 text-lg font-bold text-white">{result.job.title}</h3>
                  <p className="text-xs text-slate-500">
                    {[result.job.company, result.job.location, result.job.job_type]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                  <Badge tone={result.mode === "llm+deterministic" ? "Interview" : "Saved"}>
                    {result.mode}
                  </Badge>
                </div>
                <ScoreRing score={result.match.overall_score} size={92} label="Match" />
              </div>

              <div className="mt-4 space-y-2.5">
                {Object.entries(result.match.breakdown).map(([key, value]) => (
                  <div key={key}>
                    <div className="mb-1 flex justify-between text-xs">
                      <span className="capitalize text-slate-400">{key}</span>
                      <span className="font-medium text-slate-200">{value}%</span>
                    </div>
                    <ProgressBar value={value} />
                  </div>
                ))}
              </div>

              <div className="mt-4">
                <p className="label">Matching skills</p>
                <div className="flex flex-wrap gap-1.5">
                  {result.match.matched_skills.map((skill) => (
                    <SkillChip key={skill}>{skill}</SkillChip>
                  ))}
                  {!result.match.matched_skills.length && (
                    <span className="text-xs text-slate-500">None detected.</span>
                  )}
                </div>
              </div>
              <div className="mt-3">
                <p className="label">Missing skills</p>
                <div className="flex flex-wrap gap-1.5">
                  {result.match.missing_skills.map((skill) => (
                    <SkillChip key={skill} matched={false}>
                      {skill}
                    </SkillChip>
                  ))}
                  {!result.match.missing_skills.length && (
                    <span className="text-xs text-emerald-300">No gaps detected.</span>
                  )}
                </div>
              </div>

              <p className="mt-4 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-xs leading-relaxed text-slate-400">
                {result.match.explanation}
              </p>

              {result.match.recommendations?.length > 0 && (
                <ul className="mt-3 space-y-1.5 text-xs text-slate-300">
                  {result.match.recommendations.map((item) => (
                    <li key={item} className="flex gap-2">
                      <span className="text-brand-300">→</span> {item}
                    </li>
                  ))}
                </ul>
              )}

              <button type="button" className="btn-secondary mt-4 w-full" onClick={saveMatched}>
                <Bookmark size={15} /> Save this job
              </button>
            </Panel>
          ) : (
            <Panel title="How scoring works" subtitle="Transparent by design.">
              <ul className="space-y-3 text-sm text-slate-400">
                <li>
                  <span className="font-medium text-slate-200">Skill coverage (55%)</span> — required
                  skills detected in the description vs skills found in your resume.
                </li>
                <li>
                  <span className="font-medium text-slate-200">Experience (15%)</span> — documented
                  years against the stated requirement, with project credit.
                </li>
                <li>
                  <span className="font-medium text-slate-200">Role fit (20%)</span> — overlap with
                  the role's standard skill profile and your headline.
                </li>
                <li>
                  <span className="font-medium text-slate-200">Location (10%)</span> — city match,
                  remote friendliness or same country.
                </li>
              </ul>
              <p className="mt-4 rounded-xl border border-amber-500/20 bg-amber-500/[0.06] p-3 text-xs text-amber-200">
                The LLM may rewrite the explanation but can never change these numbers.
              </p>
            </Panel>
          )}
        </div>
      </div>

      <Panel
        title="Saved & matched jobs"
        subtitle={jobs.length ? `${jobs.length} job(s) in your workspace.` : undefined}
      >
        {loading ? (
          <Spinner />
        ) : jobs.length ? (
          <div className="grid gap-3 lg:grid-cols-2">
            {jobs.map((job) => (
              <div
                key={job.id}
                className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="truncate text-sm font-semibold text-white">{job.title}</h3>
                      {job.is_saved && <Badge tone="Offer">Saved</Badge>}
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {[job.company, job.location, job.job_type].filter(Boolean).join(" · ")}
                    </p>
                  </div>
                  {job.match && (
                    <span className="rounded-lg bg-brand-500/15 px-2.5 py-1 text-sm font-bold text-brand-200">
                      {Math.round(job.match.overall_score)}%
                    </span>
                  )}
                </div>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  {(job.match?.matched_skills || []).slice(0, 4).map((skill) => (
                    <span key={skill} className="chip">
                      {skill}
                    </span>
                  ))}
                  {(job.match?.missing_skills || []).slice(0, 2).map((skill) => (
                    <SkillChip key={skill} matched={false}>
                      {skill}
                    </SkillChip>
                  ))}
                </div>

                <div className="mt-3 flex items-center justify-between">
                  <span className="flex items-center gap-1 text-xs text-slate-500">
                    <MapPin size={12} /> {job.location || "Location not set"}
                  </span>
                  <div className="flex items-center gap-1">
                    {!job.is_saved && (
                      <button
                        type="button"
                        className="btn-ghost text-xs"
                        onClick={async () => {
                          await api.post(`/jobs/${job.id}/save`);
                          reload();
                        }}
                      >
                        <Bookmark size={13} /> Save
                      </button>
                    )}
                    <button
                      type="button"
                      className="btn-ghost text-xs text-rose-300 hover:bg-rose-500/10"
                      onClick={() => setDeleteTarget(job)}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={BriefcaseBusiness}
            title="No jobs yet"
            description="Paste a job description above to calculate your first compatibility score."
          />
        )}
      </Panel>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete this job?"
        description="The job and all of its match results will be removed."
        confirmLabel="Delete job"
        busy={busyDelete}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={deleteJob}
      />
    </div>
  );
}
