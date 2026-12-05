import { useState } from "react";
import { ArrowRight, History, Mic, Play, Send, Sparkles } from "lucide-react";

import {
  Badge,
  EmptyState,
  Notice,
  PageHeader,
  Panel,
  ProgressBar,
  ScoreRing,
  Spinner,
} from "../components/ui.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api } from "../services/api.js";
import { formatDate, upperFirst } from "../utils/format.js";

const CRITERIA = ["correctness", "clarity", "relevance", "depth"];

export default function Interview() {
  const { data: history, reload: reloadHistory } = useAsync(
    () => api.get("/interview/history"),
    []
  );
  const [form, setForm] = useState({
    role: "Python Developer",
    interview_type: "technical",
    difficulty: "medium",
    question_count: 5,
  });
  const [session, setSession] = useState(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [lastFeedback, setLastFeedback] = useState(null);

  const update = (field) => (event) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  const start = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const response = await api.post("/interview/start", {
        ...form,
        question_count: Number(form.question_count),
      });
      setSession(response.session);
      setLastFeedback(null);
      setAnswer("");
      reloadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const current = session?.questions?.find((question) => question.score === null) || null;

  const submitAnswer = async (event) => {
    event.preventDefault();
    if (!current) return;
    setError("");
    setBusy(true);
    try {
      const response = await api.post("/interview/answer", {
        question_id: current.id,
        answer,
      });
      setSession(response.session);
      setLastFeedback(response.question);
      setAnswer("");
      reloadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="animate-fade-up space-y-6">
      <PageHeader
        eyebrow="Interview coach agent"
        title="Interview Preparation"
        subtitle="Role-specific questions, then transparent scoring on correctness, clarity, relevance and depth."
      />

      <Notice message={error} onDismiss={() => setError("")} />

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Start a mock interview" subtitle="Questions use your resume skills when available.">
          <form onSubmit={start} className="space-y-3">
            <label className="block">
              <span className="label">Role</span>
              <input className="input" required value={form.role} onChange={update("role")} />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block">
                <span className="label">Interview type</span>
                <select
                  className="input"
                  value={form.interview_type}
                  onChange={update("interview_type")}
                >
                  <option value="technical">Technical</option>
                  <option value="hr">HR</option>
                  <option value="mixed">Mixed</option>
                </select>
              </label>
              <label className="block">
                <span className="label">Difficulty</span>
                <select
                  className="input"
                  value={form.difficulty}
                  onChange={update("difficulty")}
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </label>
            </div>
            <label className="block">
              <span className="label">Questions</span>
              <select
                className="input"
                value={form.question_count}
                onChange={update("question_count")}
              >
                {[3, 5, 7, 10].map((value) => (
                  <option key={value} value={value}>
                    {value} questions
                  </option>
                ))}
              </select>
            </label>
            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? <Spinner className="text-white" /> : <Play size={16} />}
              Start interview
            </button>
          </form>

          <div className="mt-5 border-t border-white/[0.06] pt-4">
            <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
              <History size={13} /> Recent sessions
            </p>
            <div className="mt-2 space-y-2">
              {(history?.sessions || []).slice(0, 5).map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-white/[0.02] px-3 py-2"
                >
                  <div>
                    <p className="text-xs font-medium text-slate-200">{item.role}</p>
                    <p className="text-[11px] text-slate-500">
                      {upperFirst(item.interview_type)} · {formatDate(item.created_at)}
                    </p>
                  </div>
                  <span className="text-sm font-semibold text-brand-200">
                    {item.overall_score ?? "—"}
                  </span>
                </div>
              ))}
              {!history?.sessions?.length && (
                <p className="text-xs text-slate-500">No completed sessions yet.</p>
              )}
            </div>
          </div>
        </Panel>

        <div className="space-y-5 xl:col-span-2">
          {!session && (
            <EmptyState
              icon={Mic}
              title="Ready when you are"
              description="Start a session to get personalised technical or HR questions. Expected answer points never leave the server."
            />
          )}

          {session && (
            <>
              <Panel>
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-lg font-bold text-white">{session.role}</h2>
                      <Badge tone="Interview">{upperFirst(session.interview_type)}</Badge>
                      <Badge tone={session.status === "completed" ? "Offer" : "Assessment"}>
                        {session.status}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      {session.answered_count}/{session.question_count} answered ·{" "}
                      {upperFirst(session.difficulty)} difficulty
                    </p>
                  </div>
                  <ScoreRing
                    score={session.overall_score || 0}
                    size={84}
                    label="Average"
                  />
                </div>
                <ProgressBar
                  className="mt-4"
                  value={(session.answered_count / Math.max(session.question_count, 1)) * 100}
                />

                {session.status === "completed" && session.summary && (
                  <div className="mt-4 rounded-xl border border-emerald-500/20 bg-emerald-500/[0.06] p-3 text-sm text-emerald-100">
                    {session.summary}
                  </div>
                )}
              </Panel>

              {current ? (
                <Panel
                  title={`Question ${current.order_index + 1}`}
                  subtitle={`${upperFirst(current.category)} · ${upperFirst(current.difficulty)}`}
                >
                  <p className="text-base font-medium leading-relaxed text-white">
                    {current.question}
                  </p>
                  <form onSubmit={submitAnswer} className="mt-4">
                    <textarea
                      required
                      rows={7}
                      className="input resize-y"
                      placeholder="Answer as you would in a real interview. Structure matters: situation, action, result."
                      value={answer}
                      onChange={(event) => setAnswer(event.target.value)}
                    />
                    <div className="mt-3 flex items-center justify-between">
                      <span className="text-xs text-slate-500">{answer.trim().length} characters</span>
                      <button type="submit" className="btn-primary" disabled={busy}>
                        {busy ? <Spinner className="text-white" /> : <Send size={15} />}
                        Submit answer
                      </button>
                    </div>
                  </form>
                </Panel>
              ) : (
                <Panel title="Session complete" subtitle="Review the feedback below or start a new round.">
                  <div className="space-y-2">
                    {(session.strengths || []).map((item) => (
                      <p key={item} className="text-sm text-emerald-200">
                        ✓ {item}
                      </p>
                    ))}
                    {(session.improvements || []).map((item) => (
                      <p key={item} className="text-sm text-amber-200">
                        → {item}
                      </p>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="btn-secondary mt-4"
                    onClick={() => {
                      setSession(null);
                      setLastFeedback(null);
                    }}
                  >
                    Start another interview <ArrowRight size={15} />
                  </button>
                </Panel>
              )}

              {lastFeedback?.feedback && (
                <Panel
                  title="Feedback on your last answer"
                  className="border-brand-500/25"
                  actions={
                    <span className="text-sm font-bold text-brand-200">
                      {Math.round(lastFeedback.score)}/100
                    </span>
                  }
                >
                  <div className="grid gap-3 sm:grid-cols-2">
                    {CRITERIA.map((criterion) => (
                      <div key={criterion}>
                        <div className="mb-1 flex justify-between text-xs">
                          <span className="capitalize text-slate-400">{criterion}</span>
                          <span className="text-slate-200">
                            {Math.round(lastFeedback.feedback[criterion] || 0)}%
                          </span>
                        </div>
                        <ProgressBar value={lastFeedback.feedback[criterion]} />
                      </div>
                    ))}
                  </div>
                  <p className="mt-4 text-sm leading-relaxed text-slate-300">
                    {lastFeedback.feedback.feedback}
                  </p>
                  {lastFeedback.feedback.improved_answer && (
                    <div className="mt-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                      <p className="label">Model answer outline</p>
                      <p className="text-sm leading-relaxed text-slate-400">
                        {lastFeedback.feedback.improved_answer}
                      </p>
                    </div>
                  )}
                  {lastFeedback.feedback.follow_up && (
                    <p className="mt-3 flex items-start gap-2 text-xs text-brand-300">
                      <Sparkles size={13} className="mt-0.5" /> {lastFeedback.feedback.follow_up}
                    </p>
                  )}
                </Panel>
              )}
            </>
          )}
        </div>
      </div>

      {history?.sessions?.length > 0 && (
        <Panel title="Interview history">
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Role</th>
                  <th>Type</th>
                  <th>Difficulty</th>
                  <th>Answered</th>
                  <th>Score</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {history.sessions.map((item) => (
                  <tr key={item.id}>
                    <td className="font-medium text-slate-200">{item.role}</td>
                    <td>{upperFirst(item.interview_type)}</td>
                    <td>{upperFirst(item.difficulty)}</td>
                    <td>
                      {item.answered_count}/{item.question_count}
                    </td>
                    <td className="font-semibold text-brand-200">{item.overall_score ?? "—"}</td>
                    <td>{formatDate(item.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </div>
  );
}
