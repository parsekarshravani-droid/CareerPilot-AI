import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  BriefcaseBusiness,
  CalendarClock,
  FileSearch,
  GraduationCap,
  KanbanSquare,
  Sparkles,
  Target,
} from "lucide-react";

import ChartCanvas from "../components/ChartCanvas.jsx";
import {
  Badge,
  EmptyState,
  Notice,
  PageHeader,
  Panel,
  ProgressBar,
  ScoreRing,
  Skeleton,
  StatCard,
} from "../components/ui.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api } from "../services/api.js";
import { formatDate, formatDateTime } from "../utils/format.js";

export default function Dashboard() {
  const { user } = useAuth();
  const { data, loading, error, reload } = useAsync(() => api.get("/dashboard"), []);

  const stats = data?.stats || {};
  const pipeline = data?.pipeline || {};
  const statuses = ["Saved", "Applied", "Assessment", "Interview", "Offer", "Rejected"];
  const firstName = (user?.full_name || "there").split(" ")[0];

  return (
    <div className="animate-fade-up space-y-6">
      <PageHeader
        eyebrow="Career overview"
        title={`Welcome back, ${firstName}`}
        subtitle="Your resume, matches, roadmap and application pipeline in one place."
        actions={
          <>
            <Link to="/resume" className="btn-secondary">
              <FileSearch size={16} /> Analyze resume
            </Link>
            <Link to="/jobs" className="btn-primary">
              <Sparkles size={16} /> Match a job
            </Link>
          </>
        }
      />

      <Notice message={error} onDismiss={reload} />

      {loading && !data ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((key) => (
            <Skeleton key={key} className="h-28" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            icon={KanbanSquare}
            label="Applications"
            value={stats.applications ?? 0}
            note={`${pipeline.Applied || 0} awaiting response`}
          />
          <StatCard
            icon={BriefcaseBusiness}
            label="Saved jobs"
            value={stats.saved_jobs ?? 0}
            note={stats.average_match ? `${stats.average_match}% average match` : "Match a job to start"}
            tone="sky"
          />
          <StatCard
            icon={CalendarClock}
            label="Upcoming interviews"
            value={stats.upcoming_interviews ?? 0}
            note={data?.follow_ups?.length ? `${data.follow_ups.length} follow-up(s) due` : "Nothing scheduled"}
            tone="amber"
          />
          <StatCard
            icon={Target}
            label="Resume score"
            value={stats.resume_score ?? "—"}
            note={data?.latest_resume ? data.latest_resume.original_filename : "Upload a resume"}
            tone="emerald"
          />
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel
          className="xl:col-span-2"
          title="Application pipeline"
          subtitle="Every tracked opportunity by stage."
          actions={
            <Link to="/applications" className="btn-ghost text-xs">
              Open tracker <ArrowUpRight size={14} />
            </Link>
          }
        >
          {data?.stats?.applications ? (
            <ChartCanvas
              type="bar"
              labels={statuses}
              datasets={[
                {
                  label: "Applications",
                  data: statuses.map((status) => pipeline[status] || 0),
                  backgroundColor: [
                    "rgba(148,163,184,0.6)",
                    "rgba(59,130,246,0.7)",
                    "rgba(251,191,36,0.7)",
                    "rgba(139,92,246,0.8)",
                    "rgba(52,211,153,0.8)",
                    "rgba(251,113,133,0.7)",
                  ],
                  borderRadius: 8,
                  maxBarThickness: 42,
                },
              ]}
              height={250}
            />
          ) : (
            <EmptyState
              icon={KanbanSquare}
              title="No applications tracked yet"
              description="Add your first application and the pipeline chart will come to life."
              action={
                <Link to="/applications" className="btn-primary">
                  Add application
                </Link>
              }
            />
          )}
        </Panel>

        <Panel
          title="Skill roadmap"
          subtitle={data?.roadmap?.target_role || "No target role set"}
          actions={
            <Link to="/skills" className="btn-ghost text-xs">
              <GraduationCap size={14} /> View
            </Link>
          }
        >
          <div className="flex items-center gap-5">
            <ScoreRing score={data?.roadmap?.progress?.percent || 0} size={96} label="Done" />
            <div className="flex-1">
              <p className="text-sm font-medium text-slate-200">
                {data?.roadmap?.progress?.completed || 0} of {data?.roadmap?.progress?.total || 0}{" "}
                tasks complete
              </p>
              <ProgressBar className="mt-3" value={data?.roadmap?.progress?.percent || 0} />
              <div className="mt-3 flex flex-wrap gap-1.5">
                {(data?.roadmap?.focus_skills || []).slice(0, 4).map((skill) => (
                  <span key={skill} className="chip">
                    {skill}
                  </span>
                ))}
              </div>
            </div>
          </div>
          {!data?.roadmap && (
            <p className="mt-4 rounded-xl border border-dashed border-white/10 p-3 text-xs text-slate-500">
              Generate a weekly roadmap in Skill Gap Analysis to track progress here.
            </p>
          )}
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel
          className="xl:col-span-2"
          title="Recommended opportunities"
          subtitle="Ranked by the explainable matching engine."
          actions={
            <Link to="/jobs" className="btn-ghost text-xs">
              All jobs <ArrowUpRight size={14} />
            </Link>
          }
        >
          {data?.recommended_jobs?.length ? (
            <div className="space-y-3">
              {data.recommended_jobs.map((job) => (
                <div
                  key={job.id}
                  className="flex flex-col gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-white">{job.title}</p>
                    <p className="truncate text-xs text-slate-500">
                      {[job.company, job.location, job.job_type].filter(Boolean).join(" · ")}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {(job.match?.matched_skills || []).slice(0, 5).map((skill) => (
                        <span key={skill} className="chip">
                          {skill}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <ScoreRing score={job.match?.overall_score || 0} size={72} label="Match" />
                    <Link to="/jobs" className="btn-secondary px-3 py-2 text-xs">
                      Review
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={BriefcaseBusiness}
              title="No matches yet"
              description="Paste a job description in Job Matching to see your compatibility score."
              action={
                <Link to="/jobs" className="btn-primary">
                  Match a job
                </Link>
              }
            />
          )}
        </Panel>

        <div className="space-y-5">
          <Panel title="Upcoming interviews" subtitle="From your application tracker.">
            {data?.upcoming_interviews?.length ? (
              <ul className="space-y-3">
                {data.upcoming_interviews.map((item) => (
                  <li
                    key={item.id}
                    className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3"
                  >
                    <p className="text-sm font-medium text-white">{item.company}</p>
                    <p className="text-xs text-slate-500">{item.role}</p>
                    <p className="mt-1.5 flex items-center gap-1.5 text-xs text-brand-300">
                      <CalendarClock size={13} />
                      {formatDateTime(item.interview_date)}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-slate-500">
                No interviews scheduled. Update an application stage to keep this accurate.
              </p>
            )}
          </Panel>

          <Panel title="Recent agent activity" subtitle="Validated tool + LLM runs.">
            {data?.recent_activity?.length ? (
              <ul className="space-y-2.5">
                {data.recent_activity.slice(0, 5).map((log) => (
                  <li key={log.id} className="flex items-start justify-between gap-3 text-xs">
                    <div>
                      <p className="font-medium text-slate-200">{log.agent_name}</p>
                      <p className="text-slate-500">{log.action}</p>
                    </div>
                    <Badge tone={log.mode === "llm" ? "Interview" : "Saved"}>{log.mode}</Badge>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-slate-500">Agent runs will appear here.</p>
            )}
          </Panel>
        </div>
      </div>

      {data?.latest_resume && (
        <p className="text-xs text-slate-600">
          Latest resume: {data.latest_resume.original_filename} · analysed{" "}
          {formatDate(data.latest_resume.updated_at)}
        </p>
      )}
    </div>
  );
}
