import { useState, FormEvent } from "react";
import {
  ShieldCheck,
  Search,
  Sparkles,
  Lock,
  CheckCircle2,
  Camera,
} from "lucide-react";
import { supabase } from "../lib/supabase";

export function AuthForm() {
  const [isSignUp, setIsSignUp] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setLoading(true);
    try {
      if (isSignUp) {
        const { error: err } = await supabase.auth.signUp({
          email,
          password,
          options: { data: { full_name: fullName } },
        });
        if (err) throw err;
        setMessage("Account created! You can sign in now.");
      } else {
        const { error: err } = await supabase.auth.signInWithPassword({
          email,
          password,
        });
        if (err) throw err;
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col">
      {/* Top brand bar */}
      <header className="border-b border-zinc-800/80 px-6 h-16 flex items-center justify-between max-w-6xl w-full mx-auto">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-400">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <span className="font-semibold tracking-tight text-zinc-100 text-base">
            Fin<span className="text-amber-400">Dora</span>
            <span className="text-zinc-500 font-normal text-xs ml-2">
              Lost &amp; Found Detective
            </span>
          </span>
        </div>
        <span className="text-xs text-zinc-400 hidden sm:inline">
          AI-Powered Campus &amp; Event Recovery
        </span>
      </header>

      {/* Split-screen hero + auth */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-10 lg:py-16 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
        {/* Left: Product Info & Workflow */}
        <div className="lg:col-span-7 space-y-8">
          <div className="space-y-4">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1 rounded-full bg-amber-500/10 text-amber-300 border border-amber-500/20">
              <Sparkles className="w-3.5 h-3.5" />
              Multi-Agent Investigation Platform
            </span>
            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-semibold tracking-tight text-zinc-100 leading-tight">
              Fin<span className="text-amber-400">Dora</span> reunites lost belongings with{" "}
              <span className="text-amber-400">AI-verified</span> certainty.
            </h1>
            <p className="text-sm sm:text-base text-zinc-400 max-w-xl leading-relaxed">
              Stop scrolling through endless lost-and-found lists. Our
              collaborative AI agents analyze photos, descriptions, locations,
              and timelines—then verify true ownership without exposing private
              details.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4 space-y-2">
              <div className="w-8 h-8 rounded-lg bg-zinc-800 flex items-center justify-center text-amber-400">
                <Camera className="w-4 h-4" />
              </div>
              <h3 className="text-sm font-medium text-zinc-100">1. Report</h3>
              <p className="text-xs text-zinc-400 leading-relaxed">
                Snap a photo and add private identifying details only you know.
              </p>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4 space-y-2">
              <div className="w-8 h-8 rounded-lg bg-zinc-800 flex items-center justify-center text-amber-400">
                <Search className="w-4 h-4" />
              </div>
              <h3 className="text-sm font-medium text-zinc-100">2. AI Match</h3>
              <p className="text-xs text-zinc-400 leading-relaxed">
                Detective Agent scores visual, semantic, zone, and time clues.
              </p>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4 space-y-2">
              <div className="w-8 h-8 rounded-lg bg-zinc-800 flex items-center justify-center text-amber-400">
                <CheckCircle2 className="w-4 h-4" />
              </div>
              <h3 className="text-sm font-medium text-zinc-100">
                3. Verify &amp; Recover
              </h3>
              <p className="text-xs text-zinc-400 leading-relaxed">
                Answer contextual questions and coordinate an approved handover.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-6 text-xs text-zinc-400 pt-1">
            <span className="inline-flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5 text-amber-400" />
              Confidential details never shown publicly
            </span>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              Human-approved handover checkpoints
            </span>
          </div>
        </div>

        {/* Right: Sign In / Sign Up Card */}
        <div className="lg:col-span-5">
          <div className="w-full max-w-md mx-auto rounded-2xl border border-zinc-800 bg-zinc-900/80 p-7 shadow-2xl">
            {/* Segmented Tab Switcher */}
            <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-zinc-950 border border-zinc-800 mb-6">
              <button
                type="button"
                onClick={() => {
                  setIsSignUp(false);
                  setError(null);
                  setMessage(null);
                }}
                className={`py-2 rounded-lg text-xs font-semibold transition ${
                  !isSignUp
                    ? "bg-amber-500 text-zinc-950"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setIsSignUp(true);
                  setError(null);
                  setMessage(null);
                }}
                className={`py-2 rounded-lg text-xs font-semibold transition ${
                  isSignUp
                    ? "bg-amber-500 text-zinc-950"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Create Account
              </button>
            </div>

            <div className="mb-5">
              <h2 className="text-lg font-semibold text-zinc-100">
                {isSignUp ? "Join the platform" : "Welcome back"}
              </h2>
              <p className="text-xs text-zinc-400 mt-0.5">
                {isSignUp
                  ? "Create an account to report or recover items."
                  : "Sign in to manage reports, matches, and verifications."}
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {isSignUp && (
                <div>
                  <label className="block text-xs font-medium text-zinc-400 mb-1.5">
                    Full Name
                  </label>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Rivera"
                    className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3.5 py-2.5 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1.5">
                  Email
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@campus.edu"
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3.5 py-2.5 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1.5">
                  Password
                </label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3.5 py-2.5 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
                />
              </div>

              {error && (
                <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg p-2.5">
                  {error}
                </p>
              )}
              {message && (
                <p className="text-xs text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 rounded-lg p-2.5">
                  {message}
                </p>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-lg bg-amber-500 hover:bg-amber-400 text-zinc-950 font-semibold py-2.5 text-sm transition disabled:opacity-50"
              >
                {loading
                  ? "Please wait..."
                  : isSignUp
                    ? "Create Account"
                    : "Sign In"}
              </button>
            </form>
          </div>
        </div>
      </main>
    </div>
  );
}
