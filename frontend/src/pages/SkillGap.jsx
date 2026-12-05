import { useEffect, useState } from "react";
import { CheckCircle2, Circle, ExternalLink, GraduationCap, Sparkles, Target } from "lucide-react";

import ChartCanvas from "../components/ChartCanvas.jsx";
import {
  EmptyState,
  Notice,
  PageHeader,
  Panel,
  ProgressBar,
  ScoreRing,
  SkillChip,
  Spinner,
} from "../components/ui.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api } from "../services/api.js";

export default function SkillGap() {
  const { user } = useAuth();
  const { data, loading, reload } = useAsync(() => api.get("/skills/roadmap"), []);
  const [role, setRole] = useState(user?.target_role || "Python Developer");
  const [weeks, setWeeks] = useState(4);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [roadmap, setRoadmap] = useState(null);
  const [readiness, setReadiness] = useState(null);

  useEffect(() => {
    if (data?.roadmap) setRoadmap(data.roadmap);
  }, [data]);

  useEffect(() => {
    if (!roadmap?.target_role) {
      setReadiness(null);
      return;
    }
    api
      .get(`/skills/readiness?role=${encodeURIComponent(roadmap.target_role)}`)
      .then(setReadiness)
      .catch(() => setReadiness(null));
  }, [roadmap?.target_role]);

  const analyze = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const response = await api.post("/skills/analyze", {
        target_role: role,
        weeks: Number(weeks),
      });
      setRoadmap(response.roadmap);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const toggleTask = async (task) => {
    try {
      await api.patch(`/skills/tasks/${task.id}`, { completed: !task.completed });
      const response = await api.get("/skills/roadmap");
      setRoadmap(response.roadmap);
      reload();
    } catch (err) {
      setError(err.message);
    }
  };

  const progress = roadmap?.progress || { completed: 0, total: 0, percent: 0 };
  const matched = readiness?.matched || [];
  const missing = readiness?.missing || [];
  const focus = roadmap?.focus_skills?.length ? roadmap.focus_skills : missing;
  const readinessScore = readiness?.readiness ?? progress.percent;

  return (
    <div className="animate-fade-up space-y-6">
      <PageHeader
        eyebrow="Skill Gap agent"
        title="Skill Gap Analysis"
        subtitle="Compare your skills with a target role, then work a weekly plan with real resources."
      />

      <Notice message={error} onDismiss={() => setError("")} />

      <Panel>
        <form onSubmit={analyze} className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <label className="block flex-1">
            <span className="label">Target role</span>
            <input
              required
              className="input"
              placeholder="AI/ML Engineer"
              value={role}
              onChange={(event) => setRole(event.target.value)}
            />
          </label>
          <label className="block sm:w-40">
            <span className="label">Plan length</span>
            <select
              className="input"
              value={weeks}
              onChange={(event) => setWeeks(event.target.value)}
            >
              {[2, 3, 4, 6, 8].map((value) => (
                <option key={value} value={value}>
                  {value} weeks
                </option>
              ))}
            </select>
          </label>
          <button type="submit" className="btn-primary" disabled={busy}>
            {busy ? <Spinner className="text-white" /> : <Sparkles size={16} />}
            Build roadmap
          </button>
        </form>
        <p className="mt-2 text-xs text-slate-500">
          Required skills come from a curated role taxonomy; resources are fixed, real documentation
          links.
        </p>
      </Panel>

      {loading && !roadmap && <Panel><Spinner /></Panel>}

      {!loading && !roadmap && (
        <EmptyState
          icon={GraduationCap}
          title="No roadmap yet"
          description="Pick a target role above. Your analysed resume skills are compared with the role requirements."
        />
      )}

      {roadmap && (
        <>
          <div className="grid gap-5 lg:grid-cols-3">
            <Panel className="lg:col-span-2">
              <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
                <ScoreRing score={readinessScore} size={116} label="Ready" />
                <div className="flex-1">
                  <h2 className="text-xl font-bold text-white">{roadmap.target_role}</h2>
                  <p className="mt-1 text-sm leading-relaxed text-slate-400">{roadmap.summary}</p>
                  <div className="mt-3">
                    <div className="mb-1.5 flex justify-between text-xs text-slate-400">
                      <span>Task progress</span>
                      <span>
                        {progress.completed}/{progress.total}
                      </span>
                    </div>
                    <ProgressBar value={progress.percent} tone="emerald" />
                  </div>
                </div>
              </div>

              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="label">Skills you already have</p>
                  <div className="flex flex-wrap gap-1.5">
                    {matched.map((skill) => (
                      <SkillChip key={`${skill}-have`}>{skill}</SkillChip>
                    ))}
                    {!matched.length && (
                      <span className="text-xs text-slate-500">Analyse a resume first.</span>
                    )}
                  </div>
                </div>
                <div>
                  <p className="label">Priority gaps</p>
                  <div className="flex flex-wrap gap-1.5">
                    {focus.map((skill) => (
                      <SkillChip key={skill} matched={false}>
                        {skill}
                      </SkillChip>
                    ))}
                    {!focus.length && (
                      <span className="text-xs text-emerald-300">No priority gaps detected.</span>
                    )}
                  </div>
                </div>
              </div>
            </Panel>

            <Panel title="Coverage" subtitle="Role requirements vs current skills.">
              <ChartCanvas
                type="doughnut"
                labels={["Matched", "Missing"]}
                datasets={[
                  {
                    data: [matched.length, missing.length],
                    backgroundColor: ["rgba(52,211,153,0.8)", "rgba(251,113,133,0.75)"],
                    borderColor: "rgba(10,16,32,1)",
                    borderWidth: 3,
                  },
                ]}
                height={220}
                options={{ cutout: "68%" }}
              />
              <p className="mt-2 flex items-center gap-2 text-xs text-slate-500">
                <Target size={13} /> Readiness is computed, not generated by the LLM.
              </p>
            </Panel>
          </div>

          <Panel title="Weekly roadmap" subtitle="Learn → build → explain, every week.">
            <div className="space-y-4">
              {roadmap.weeks.map((week) => (
                <div
                  key={week.week}
                  className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4"
                >
                  <div className="mb-3 flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-white">
                      Week {week.week}
                      {week.tasks[0]?.skill ? ` · ${week.tasks[0].skill}` : ""}
                    </h3>
                    <span className="text-xs text-slate-500">
                      {week.tasks.filter((task) => task.completed).length}/{week.tasks.length} done
                    </span>
                  </div>
                  <ul className="space-y-2">
                    {week.tasks.map((task) => (
                      <li
                        key={task.id}
                        className="flex items-start gap-3 rounded-lg border border-white/[0.04] bg-navy-900/40 p-3"
                      >
                        <button
                          type="button"
                          onClick={() => toggleTask(task)}
                          className="mt-0.5 text-slate-500 transition hover:text-emerald-300"
                          aria-label={task.completed ? "Mark incomplete" : "Mark complete"}
                        >
                          {task.completed ? (
                            <CheckCircle2 size={18} className="text-emerald-400" />
                          ) : (
                            <Circle size={18} />
                          )}
                        </button>
                        <div className="min-w-0 flex-1">
                          <p
                            className={`text-sm font-medium ${
                              task.completed ? "text-slate-500 line-through" : "text-slate-200"
                            }`}
                          >
                            {task.title}
                          </p>
                          <p className="mt-0.5 text-xs text-slate-500">{task.description}</p>
                          {task.resource_url && (
                            <a
                              href={task.resource_url}
                              target="_blank"
                              rel="noreferrer noopener"
                              className="mt-1.5 inline-flex items-center gap-1 text-xs font-medium text-brand-300 hover:text-brand-200"
                            >
                              {task.resource_title || "Resource"} <ExternalLink size={12} />
                            </a>
                          )}
                        </div>
                        <span className="shrink-0 text-xs text-slate-600">
                          {task.estimated_hours}h
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}
