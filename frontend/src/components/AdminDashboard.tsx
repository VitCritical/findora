import { useEffect, useState } from "react";
import { Shield, CheckCircle, XCircle, AlertOctagon, PackageCheck } from "lucide-react";
import {
  AdminCase,
  AdminStats,
  fetchAdminCases,
  fetchAdminStats,
  submitAdminDecision,
} from "../lib/api";

export function AdminDashboard() {
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [cases, setCases] = useState<AdminCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [method, setMethod] = useState<Record<string, "verified_meetup" | "campus_desk">>({});
  const [instructions, setInstructions] = useState<Record<string, string>>({});

  async function loadAll() {
    setLoading(true);
    setError(null);
    try {
      const [s, c] = await Promise.all([fetchAdminStats(), fetchAdminCases()]);
      setStats(s);
      setCases(c);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load admin data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleDecision(
    matchId: string,
    action: "approve" | "reject" | "dispute" | "complete"
  ) {
    setError(null);
    try {
      await submitAdminDecision(matchId, {
        action,
        handover_method: method[matchId] || "verified_meetup",
        handover_instructions: instructions[matchId] || "",
        note: `Admin action: ${action}`,
      });
      await loadAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed.");
    }
  }

  if (loading) {
    return <p className="text-sm text-zinc-400">Loading admin moderation queue...</p>;
  }

  return (
    <div className="space-y-6">
      {error && (
        <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg p-3">
          {error}
        </p>
      )}

      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {[
            ["Lost Reports", stats.lost_reports],
            ["Found Reports", stats.found_reports],
            ["Total Matches", stats.potential_matches],
            ["Pending Reviews", stats.pending_reviews],
            ["Recovered", stats.recovered_items],
          ].map(([label, val]) => (
            <div
              key={String(label)}
              className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4"
            >
              <span className="text-xs text-zinc-400 block">{label}</span>
              <span className="text-2xl font-semibold text-zinc-100 mt-1 block">
                {val}
              </span>
            </div>
          ))}
        </div>
      )}

      <div className="space-y-4">
        {cases.map((c) => {
          const mId = c.match.id;
          const recStatus = c.recovery_record?.status || "pending_approval";
          return (
            <div
              key={mId}
              className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-6 space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Shield className="w-4 h-4 text-amber-400" />
                  <span className="font-semibold text-sm text-zinc-100">
                    {c.lost_report.title} ↔ {c.found_report.title}
                  </span>
                </div>
                <span className="text-xs px-2.5 py-1 rounded bg-zinc-800 text-zinc-300 uppercase">
                  Match: {c.match.status} · Recovery: {recStatus}
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl border border-zinc-800 bg-zinc-950 p-3.5 space-y-1">
                  <span className="text-rose-400 font-semibold uppercase">Lost Report</span>
                  <p className="text-zinc-300">{c.lost_report.description}</p>
                  <p className="text-amber-300/90">
                    Private: {c.lost_report.private_details || "None"}
                  </p>
                </div>
                <div className="rounded-xl border border-zinc-800 bg-zinc-950 p-3.5 space-y-1">
                  <span className="text-emerald-400 font-semibold uppercase">Found Report</span>
                  <p className="text-zinc-300">{c.found_report.description}</p>
                  <p className="text-amber-300/90">
                    Private: {c.found_report.private_details || "None"}
                  </p>
                </div>
              </div>

              {c.verification_questions.length > 0 && (
                <div className="rounded-xl border border-zinc-800 bg-zinc-950 p-4 space-y-2 text-xs">
                  <span className="font-semibold text-amber-400 uppercase block">
                    Verification Q&amp;A ({c.verification_session?.status})
                  </span>
                  {c.verification_questions.map((q) => (
                    <div key={q.id} className="border-t border-zinc-800/80 pt-2">
                      <p className="text-zinc-200">Q: {q.question_text}</p>
                      <p className="text-zinc-400">
                        Hint: {q.expected_evidence_hint}
                      </p>
                      <p className="text-emerald-300">
                        Claimant Answer: {q.claimant_answer || "(not answered yet)"}
                      </p>
                    </div>
                  ))}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <select
                  value={method[mId] || "verified_meetup"}
                  onChange={(e) =>
                    setMethod((p) => ({
                      ...p,
                      [mId]: e.target.value as "verified_meetup" | "campus_desk",
                    }))
                  }
                  className="rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-xs text-zinc-100"
                >
                  <option value="verified_meetup">Verified Meetup</option>
                  <option value="campus_desk">Campus Lost &amp; Found Desk</option>
                </select>
                <input
                  type="text"
                  value={instructions[mId] || ""}
                  onChange={(e) =>
                    setInstructions((p) => ({ ...p, [mId]: e.target.value }))
                  }
                  placeholder="Handover instructions (location / desk / time)..."
                  className="rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-xs text-zinc-100"
                />
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => handleDecision(mId, "approve")}
                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-semibold px-3 py-1.5 text-xs"
                >
                  <CheckCircle className="w-3.5 h-3.5" /> Approve
                </button>
                <button
                  onClick={() => handleDecision(mId, "complete")}
                  className="inline-flex items-center gap-1 rounded-lg bg-amber-500 hover:bg-amber-400 text-zinc-950 font-semibold px-3 py-1.5 text-xs"
                >
                  <PackageCheck className="w-3.5 h-3.5" /> Mark Recovered
                </button>
                <button
                  onClick={() => handleDecision(mId, "dispute")}
                  className="inline-flex items-center gap-1 rounded-lg border border-amber-500/40 text-amber-300 hover:bg-amber-500/10 px-3 py-1.5 text-xs"
                >
                  <AlertOctagon className="w-3.5 h-3.5" /> Dispute
                </button>
                <button
                  onClick={() => handleDecision(mId, "reject")}
                  className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 text-rose-300 hover:bg-rose-500/10 px-3 py-1.5 text-xs"
                >
                  <XCircle className="w-3.5 h-3.5" /> Reject
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

