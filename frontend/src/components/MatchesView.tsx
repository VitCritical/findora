import { useEffect, useState } from "react";
import { ShieldAlert, Sparkles, CheckCircle2, AlertTriangle } from "lucide-react";
import {
  fetchMyMatches,
  MatchItem,
  startVerification,
  submitVerificationAnswers,
  VerificationSessionResponse,
} from "../lib/api";

export function MatchesView() {
  const [matches, setMatches] = useState<MatchItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeSession, setActiveSession] =
    useState<VerificationSessionResponse | null>(null);
  const [activeMatchId, setActiveMatchId] = useState<string | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [evalMessage, setEvalMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchMyMatches()
      .then(setMatches)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load matches"))
      .finally(() => setLoading(false));
  }, []);

  async function handleStartVerification(matchId: string) {
    setError(null);
    setEvalMessage(null);
    setSubmitting(true);
    try {
      const sess = await startVerification(matchId);
      setActiveMatchId(matchId);
      setActiveSession(sess);
      const initial: Record<string, string> = {};
      sess.questions.forEach((q) => {
        initial[q.id] = q.claimant_answer || "";
      });
      setAnswers(initial);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start verification.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmitAnswers() {
    if (!activeSession) return;
    setSubmitting(true);
    setError(null);
    try {
      const payload = activeSession.questions.map((q) => ({
        question_id: q.id,
        answer: answers[q.id] || "",
      }));
      const res = await submitVerificationAnswers(activeSession.session_id, payload);
      setEvalMessage(
        `${res.evaluation.overall_recommendation.replace(/_/g, " ")}: ${res.evaluation.summary}`
      );
      const refreshed = await fetchMyMatches();
      setMatches(refreshed);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return <p className="text-sm text-zinc-400">Investigating potential matches...</p>;
  }

  if (matches.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-800 bg-zinc-900/40 p-10 text-center">
        <p className="text-sm text-zinc-400">
          No potential matches discovered yet. Our Detective Agent runs automatically when reports are submitted.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {error && (
        <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg p-3">
          {error}
        </p>
      )}

      {matches.map((m) => {
        const b = m.score_breakdown;
        const isExpanded = activeMatchId === m.id && activeSession;
        return (
          <div
            key={m.id}
            className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-6 space-y-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-amber-400" />
                <span className="text-sm font-semibold text-zinc-100">
                  {m.lost_report.title} ↔ {m.found_report.title}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs px-2.5 py-1 rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/20 font-medium">
                  {b.evidence_label} ({m.match_score.toFixed(2)})
                </span>
                <span className="text-xs uppercase text-zinc-400">{m.status}</span>
              </div>
            </div>

            <p className="text-sm text-zinc-300">{m.detective_explanation}</p>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
              <div className="rounded-lg bg-zinc-950 border border-zinc-800 p-2.5">
                <span className="text-zinc-500 block">Attributes</span>
                <span className="font-semibold text-zinc-200">{b.attribute_score.toFixed(2)}</span>
              </div>
              <div className="rounded-lg bg-zinc-950 border border-zinc-800 p-2.5">
                <span className="text-zinc-500 block">Semantic</span>
                <span className="font-semibold text-zinc-200">{b.semantic_score.toFixed(2)}</span>
              </div>
              <div className="rounded-lg bg-zinc-950 border border-zinc-800 p-2.5">
                <span className="text-zinc-500 block">Location</span>
                <span className="font-semibold text-zinc-200">{b.location_score.toFixed(2)}</span>
              </div>
              <div className="rounded-lg bg-zinc-950 border border-zinc-800 p-2.5">
                <span className="text-zinc-500 block">Timeline</span>
                <span className="font-semibold text-zinc-200">{b.time_score.toFixed(2)}</span>
              </div>
            </div>

            {(b.matching_evidence.length > 0 || b.conflicting_evidence.length > 0) && (
              <div className="flex flex-wrap gap-2 text-xs">
                {b.matching_evidence.map((ev, idx) => (
                  <span
                    key={`m-${idx}`}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/20"
                  >
                    <CheckCircle2 className="w-3 h-3" />
                    {ev}
                  </span>
                ))}
                {b.conflicting_evidence.map((ev, idx) => (
                  <span
                    key={`c-${idx}`}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-rose-500/10 text-rose-300 border border-rose-500/20"
                  >
                    <AlertTriangle className="w-3 h-3" />
                    {ev}
                  </span>
                ))}
              </div>
            )}

            {m.is_claimant && !isExpanded && (
              <button
                onClick={() => handleStartVerification(m.id)}
                disabled={submitting}
                className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-zinc-950 font-semibold px-4 py-2 text-xs transition disabled:opacity-50"
              >
                <ShieldAlert className="w-3.5 h-3.5" />
                Verify Ownership
              </button>
            )}

            {isExpanded && (
              <div className="rounded-xl border border-zinc-800 bg-zinc-950 p-4 space-y-4">
                <h4 className="text-xs font-semibold uppercase tracking-wide text-amber-400">
                  Ownership Verification Questions
                </h4>
                {activeSession.questions.map((q) => (
                  <div key={q.id} className="space-y-1.5">
                    <label className="block text-xs text-zinc-200">
                      {q.question_index + 1}. {q.question_text}
                    </label>
                    <input
                      type="text"
                      value={answers[q.id] || ""}
                      onChange={(e) =>
                        setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                      }
                      placeholder="Your answer..."
                      className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-zinc-100 focus:border-amber-500 focus:outline-none"
                    />
                  </div>
                ))}

                {evalMessage && (
                  <p className="text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/20 rounded-lg p-2.5">
                    {evalMessage}
                  </p>
                )}

                <button
                  onClick={handleSubmitAnswers}
                  disabled={submitting}
                  className="rounded-lg bg-amber-500 hover:bg-amber-400 text-zinc-950 font-semibold px-4 py-2 text-xs transition disabled:opacity-50"
                >
                  {submitting ? "Evaluating..." : "Submit Answers"}
                </button>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

