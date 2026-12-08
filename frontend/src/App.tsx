import { useEffect, useState } from "react";
import { Session } from "@supabase/supabase-js";
import {
  LogOut,
  PlusCircle,
  Search,
  FileText,
  MapPin,
  Sparkles,
  Bell,
  Shield,
} from "lucide-react";
import { supabase } from "./lib/supabase";
import {
  browseReports,
  fetchMe,
  fetchMyReports,
  fetchNotifications,
  ReportItem,
  UserProfile,
} from "./lib/api";
import { AuthForm } from "./components/AuthForm";
import { ReportForm } from "./components/ReportForm";
import { MatchesView } from "./components/MatchesView";
import { NotificationsView } from "./components/NotificationsView";
import { AdminDashboard } from "./components/AdminDashboard";

type Tab = "mine" | "matches" | "browse" | "alerts" | "admin" | "new";

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [unreadCount, setUnreadCount] = useState(0);
  const [tab, setTab] = useState<Tab>("mine");
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, s) => setSession(s));
    return () => subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (!session) {
      setProfile(null);
      return;
    }
    fetchMe().then(setProfile).catch(console.error);
    fetchNotifications()
      .then((list) => setUnreadCount(list.filter((n) => !n.is_read).length))
      .catch(console.error);
  }, [session]);

  useEffect(() => {
    if (!session || tab !== "mine" && tab !== "browse") return;
    setLoading(true);
    const loader = tab === "mine" ? fetchMyReports() : browseReports();
    loader
      .then(setReports)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [session, tab]);

  if (!session) {
    return <AuthForm />;
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <header className="border-b border-zinc-800/80 bg-zinc-950/90 backdrop-blur sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <span className="font-semibold tracking-tight text-zinc-100">
              Lost &amp; Found <span className="text-amber-400">Detective</span>
            </span>
            <nav className="flex items-center gap-1">
              <button
                onClick={() => setTab("mine")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === "mine"
                    ? "bg-zinc-800 text-zinc-100"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <FileText className="w-3.5 h-3.5" />
                My Reports
              </button>
              <button
                onClick={() => setTab("matches")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === "matches"
                    ? "bg-zinc-800 text-zinc-100"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <Sparkles className="w-3.5 h-3.5 text-amber-400" />
                Matches
              </button>
              <button
                onClick={() => setTab("browse")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === "browse"
                    ? "bg-zinc-800 text-zinc-100"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <Search className="w-3.5 h-3.5" />
                Browse
              </button>
              <button
                onClick={() => setTab("alerts")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === "alerts"
                    ? "bg-zinc-800 text-zinc-100"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <Bell className="w-3.5 h-3.5" />
                Alerts
                {unreadCount > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full bg-amber-500 text-zinc-950 text-[10px] font-bold">
                    {unreadCount}
                  </span>
                )}
              </button>
              {profile?.role === "admin" && (
                <button
                  onClick={() => setTab("admin")}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                    tab === "admin"
                      ? "bg-zinc-800 text-amber-300"
                      : "text-amber-400/80 hover:text-amber-300"
                  }`}
                >
                  <Shield className="w-3.5 h-3.5" />
                  Admin
                </button>
              )}
              <button
                onClick={() => setTab("new")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  tab === "new"
                    ? "bg-amber-500 text-zinc-950"
                    : "text-amber-400 hover:bg-amber-500/10"
                }`}
              >
                <PlusCircle className="w-3.5 h-3.5" />
                Report Item
              </button>
            </nav>
          </div>

          <button
            onClick={() => supabase.auth.signOut()}
            className="flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-200"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8">
        {tab === "new" ? (
          <ReportForm
            userId={session.user.id}
            onCreated={() => setTab("mine")}
          />
        ) : tab === "matches" ? (
          <MatchesView />
        ) : tab === "alerts" ? (
          <NotificationsView onCountChange={setUnreadCount} />
        ) : tab === "admin" ? (
          <AdminDashboard />
        ) : loading ? (
          <p className="text-sm text-zinc-400">Loading reports...</p>
        ) : reports.length === 0 ? (
          <div className="rounded-2xl border border-zinc-800 bg-zinc-900/40 p-10 text-center">
            <p className="text-sm text-zinc-400">No reports found yet.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {reports.map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-2.5"
              >
                <div className="flex items-center justify-between">
                  <span
                    className={`text-[11px] font-semibold uppercase px-2 py-0.5 rounded-md ${
                      item.report_type === "lost"
                        ? "bg-rose-500/15 text-rose-400 border border-rose-500/20"
                        : "bg-emerald-500/15 text-emerald-400 border border-emerald-500/20"
                    }`}
                  >
                    {item.report_type}
                  </span>
                  <span className="text-xs text-zinc-500 uppercase">
                    {item.status}
                  </span>
                </div>
                <h3 className="font-medium text-zinc-100">{item.title}</h3>
                <p className="text-xs text-zinc-400 line-clamp-2">
                  {item.description}
                </p>
                <div className="flex items-center gap-1.5 text-xs text-zinc-500 pt-1">
                  <MapPin className="w-3.5 h-3.5" />
                  <span>
                    {item.location_zone}
                    {item.location_detail ? ` · ${item.location_detail}` : ""}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}

