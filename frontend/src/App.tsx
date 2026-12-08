import { useEffect, useMemo, useState } from "react";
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
  Home,
  Lock,
  Clock,
  ArrowRight,
  Tag,
  User,
} from "lucide-react";
import { supabase } from "./lib/supabase";
import {
  browseReports,
  fetchMe,
  fetchMyMatches,
  fetchMyReports,
  fetchNotifications,
  MatchItem,
  ReportCategory,
  ReportItem,
  ReportType,
  UserProfile,
} from "./lib/api";
import { AuthForm } from "./components/AuthForm";
import { ReportForm } from "./components/ReportForm";
import { MatchesView } from "./components/MatchesView";
import { NotificationsView } from "./components/NotificationsView";
import { AdminDashboard } from "./components/AdminDashboard";
import { Logo } from "./components/Logo";
import { ProfileView } from "./components/ProfileView";

type Tab = "home" | "mine" | "matches" | "browse" | "alerts" | "admin" | "profile" | "new";

const STATUS_STYLES: Record<string, string> = {
  open: "bg-zinc-800 text-zinc-300",
  matched: "bg-amber-500/15 text-amber-300 border border-amber-500/20",
  in_verification: "bg-sky-500/15 text-sky-300 border border-sky-500/20",
  recovered: "bg-emerald-500/15 text-emerald-300 border border-emerald-500/20",
  closed: "bg-zinc-800/60 text-zinc-500",
};

function ReportCard({ item, showLock }: { item: ReportItem; showLock?: boolean }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-3 hover:border-zinc-700 transition">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`text-[11px] font-semibold uppercase px-2 py-0.5 rounded-md ${
              item.report_type === "lost"
                ? "bg-rose-500/15 text-rose-400 border border-rose-500/20"
                : "bg-emerald-500/15 text-emerald-400 border border-emerald-500/20"
            }`}
          >
            {item.report_type}
          </span>
          <span className="inline-flex items-center gap-1 text-[11px] text-zinc-400 bg-zinc-950 border border-zinc-800 px-2 py-0.5 rounded-md">
            <Tag className="w-3 h-3" />
            {item.category.replace("_", " ")}
          </span>
        </div>
        <span
          className={`text-[11px] font-medium uppercase px-2 py-0.5 rounded-md ${
            STATUS_STYLES[item.status] || "bg-zinc-800 text-zinc-400"
          }`}
        >
          {item.status.replace("_", " ")}
        </span>
      </div>

      <h3 className="font-medium text-zinc-100">{item.title}</h3>
      <p className="text-xs text-zinc-400 line-clamp-2 leading-relaxed">
        {item.description}
      </p>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs text-zinc-500">
        <span className="inline-flex items-center gap-1">
          <MapPin className="w-3.5 h-3.5" />
          {item.location_zone}
          {item.location_detail ? ` · ${item.location_detail}` : ""}
        </span>
        <span className="inline-flex items-center gap-1">
          <Clock className="w-3.5 h-3.5" />
          {new Date(item.occurred_at).toLocaleDateString()}
        </span>
      </div>

      {showLock && item.private_details && (
        <div className="flex items-center gap-1.5 text-[11px] text-amber-400/90 pt-1 border-t border-zinc-800/80">
          <Lock className="w-3 h-3" />
          Confidential verification details protected
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [unreadCount, setUnreadCount] = useState(0);
  const [tab, setTab] = useState<Tab>("home");
  const [newReportType, setNewReportType] = useState<ReportType>("lost");

  const [myReports, setMyReports] = useState<ReportItem[]>([]);
  const [browseList, setBrowseList] = useState<ReportItem[]>([]);
  const [myMatches, setMyMatches] = useState<MatchItem[]>([]);
  const [loading, setLoading] = useState(false);

  // Browse filters
  const [browseType, setBrowseType] = useState<"all" | ReportType>("all");
  const [browseCategory, setBrowseCategory] = useState<"all" | ReportCategory>("all");
  const [browseQuery, setBrowseQuery] = useState("");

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
    fetchMyReports().then(setMyReports).catch(console.error);
    fetchMyMatches().then(setMyMatches).catch(console.error);
  }, [session]);

  useEffect(() => {
    if (!session) return;
    if (tab === "mine") {
      setLoading(true);
      fetchMyReports()
        .then(setMyReports)
        .catch(console.error)
        .finally(() => setLoading(false));
    } else if (tab === "browse") {
      setLoading(true);
      browseReports()
        .then(setBrowseList)
        .catch(console.error)
        .finally(() => setLoading(false));
    }
  }, [session, tab]);

  const filteredBrowse = useMemo(() => {
    return browseList.filter((item) => {
      if (browseType !== "all" && item.report_type !== browseType) return false;
      if (browseCategory !== "all" && item.category !== browseCategory) return false;
      if (browseQuery.trim()) {
        const q = browseQuery.toLowerCase();
        const hay = `${item.title} ${item.description} ${item.location_zone}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [browseList, browseType, browseCategory, browseQuery]);

  function openNewReport(type: ReportType) {
    setNewReportType(type);
    setTab("new");
  }

  if (!session) {
    return <AuthForm />;
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <header className="border-b border-zinc-800/80 bg-zinc-950/90 backdrop-blur sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-5 overflow-x-auto">
            <button
              onClick={() => setTab("home")}
              className="shrink-0"
            >
              <Logo size="sm" />
            </button>
            <nav className="flex items-center gap-1">
              {[
                { id: "home" as Tab, label: "Home", icon: Home },
                { id: "mine" as Tab, label: "My Reports", icon: FileText },
                { id: "matches" as Tab, label: "Matches", icon: Sparkles },
                { id: "browse" as Tab, label: "Browse", icon: Search },
              ].map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  onClick={() => setTab(id)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium shrink-0 transition ${
                    tab === id
                      ? "bg-zinc-800 text-zinc-100"
                      : "text-zinc-400 hover:text-zinc-200"
                  }`}
                >
                  <Icon
                    className={`w-3.5 h-3.5 ${
                      id === "matches" ? "text-amber-400" : ""
                    }`}
                  />
                  {label}
                </button>
              ))}

              <button
                onClick={() => setTab("alerts")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium shrink-0 transition ${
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
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium shrink-0 transition ${
                    tab === "admin"
                      ? "bg-zinc-800 text-amber-300"
                      : "text-amber-400/80 hover:text-amber-300"
                  }`}
                >
                  <Shield className="w-3.5 h-3.5" />
                  Admin
                </button>
              )}
            </nav>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <button
              onClick={() => openNewReport("lost")}
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-zinc-950 text-xs font-semibold transition"
            >
              <PlusCircle className="w-3.5 h-3.5" />
              Report Item
            </button>
            <button
              onClick={() => setTab("profile")}
              className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium transition ${
                tab === "profile"
                  ? "bg-zinc-800 text-zinc-100"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
              title="Profile & Settings"
            >
              <User className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Profile</span>
            </button>
            <button
              onClick={() => supabase.auth.signOut()}
              className="flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-200"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Sign Out</span>
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-8">
        {tab === "home" && (
          <div className="space-y-8">
            {/* Welcome & Quick Actions */}
            <div className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-6 sm:p-8 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
              <div className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <h1 className="text-xl sm:text-2xl font-semibold text-zinc-100">
                    Welcome{profile?.full_name ? `, ${profile.full_name}` : ""}
                  </h1>
                  {profile?.role === "admin" && (
                    <span className="text-[11px] font-semibold uppercase px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/20">
                      Admin
                    </span>
                  )}
                </div>
                <p className="text-sm text-zinc-400">
                  Report a lost or found item, review AI-discovered matches, or
                  verify ownership.
                </p>
              </div>

              <div className="flex flex-wrap gap-3">
                <button
                  onClick={() => openNewReport("lost")}
                  className="inline-flex items-center gap-2 rounded-xl bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/30 px-4 py-2.5 text-xs font-semibold transition"
                >
                  <PlusCircle className="w-4 h-4" />
                  I Lost an Item
                </button>
                <button
                  onClick={() => openNewReport("found")}
                  className="inline-flex items-center gap-2 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/30 px-4 py-2.5 text-xs font-semibold transition"
                >
                  <PlusCircle className="w-4 h-4" />
                  I Found an Item
                </button>
              </div>
            </div>

            {/* At-a-Glance Stats */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <button
                onClick={() => setTab("mine")}
                className="text-left rounded-xl border border-zinc-800 bg-zinc-900/50 hover:border-zinc-700 p-5 transition group"
              >
                <span className="text-xs text-zinc-400">My Reports</span>
                <div className="flex items-center justify-between mt-1">
                  <span className="text-2xl font-semibold text-zinc-100">
                    {myReports.length}
                  </span>
                  <ArrowRight className="w-4 h-4 text-zinc-500 group-hover:text-zinc-300 transition" />
                </div>
              </button>

              <button
                onClick={() => setTab("matches")}
                className="text-left rounded-xl border border-zinc-800 bg-zinc-900/50 hover:border-amber-500/40 p-5 transition group"
              >
                <span className="text-xs text-zinc-400">Potential Matches</span>
                <div className="flex items-center justify-between mt-1">
                  <span className="text-2xl font-semibold text-amber-400">
                    {myMatches.length}
                  </span>
                  <ArrowRight className="w-4 h-4 text-zinc-500 group-hover:text-amber-400 transition" />
                </div>
              </button>

              <button
                onClick={() => setTab("alerts")}
                className="text-left rounded-xl border border-zinc-800 bg-zinc-900/50 hover:border-zinc-700 p-5 transition group"
              >
                <span className="text-xs text-zinc-400">Unread Alerts</span>
                <div className="flex items-center justify-between mt-1">
                  <span className="text-2xl font-semibold text-zinc-100">
                    {unreadCount}
                  </span>
                  <ArrowRight className="w-4 h-4 text-zinc-500 group-hover:text-zinc-300 transition" />
                </div>
              </button>
            </div>

            {/* Recent Reports or Getting Started */}
            {myReports.length > 0 ? (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-zinc-200">
                    Your Recent Reports
                  </h2>
                  <button
                    onClick={() => setTab("mine")}
                    className="text-xs text-amber-400 hover:text-amber-300"
                  >
                    View all
                  </button>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {myReports.slice(0, 4).map((item) => (
                    <ReportCard key={item.id} item={item} showLock />
                  ))}
                </div>
              </div>
            ) : (
              <div className="rounded-2xl border border-zinc-800 bg-zinc-900/40 p-8 text-center space-y-3">
                <h2 className="text-base font-medium text-zinc-100">
                  No reports yet — get started in 30 seconds
                </h2>
                <p className="text-xs text-zinc-400 max-w-md mx-auto">
                  Submit a lost or found item above. Our Detective Agent will
                  automatically extract visual attributes and search for matches.
                </p>
              </div>
            )}
          </div>
        )}

        {tab === "new" && (
          <ReportForm
            userId={session.user.id}
            initialType={newReportType}
            onCreated={(created) => {
              setMyReports((prev) => [created, ...prev]);
              setTab("mine");
            }}
          />
        )}

        {tab === "matches" && <MatchesView />}
        {tab === "alerts" && <NotificationsView onCountChange={setUnreadCount} />}
        {tab === "admin" && <AdminDashboard />}
        {tab === "profile" && profile && (
          <ProfileView profile={profile} onUpdated={setProfile} />
        )}

        {tab === "mine" &&
          (loading ? (
            <p className="text-sm text-zinc-400">Loading your reports...</p>
          ) : myReports.length === 0 ? (
            <div className="rounded-2xl border border-zinc-800 bg-zinc-900/40 p-10 text-center space-y-4">
              <p className="text-sm text-zinc-400">
                You haven&apos;t submitted any reports yet.
              </p>
              <div className="flex justify-center gap-3">
                <button
                  onClick={() => openNewReport("lost")}
                  className="rounded-lg bg-amber-500 hover:bg-amber-400 text-zinc-950 font-semibold px-4 py-2 text-xs"
                >
                  Report Lost Item
                </button>
                <button
                  onClick={() => openNewReport("found")}
                  className="rounded-lg border border-zinc-700 hover:border-zinc-600 text-zinc-200 px-4 py-2 text-xs"
                >
                  Report Found Item
                </button>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {myReports.map((item) => (
                <ReportCard key={item.id} item={item} showLock />
              ))}
            </div>
          ))}

        {tab === "browse" && (
          <div className="space-y-5">
            {/* Filter Bar */}
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-3 flex flex-wrap items-center gap-3">
              <div className="flex gap-1 p-1 rounded-lg bg-zinc-950 border border-zinc-800">
                {(["all", "lost", "found"] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setBrowseType(t)}
                    className={`px-3 py-1 rounded-md text-xs font-medium uppercase transition ${
                      browseType === t
                        ? "bg-amber-500 text-zinc-950"
                        : "text-zinc-400 hover:text-zinc-200"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>

              <select
                value={browseCategory}
                onChange={(e) =>
                  setBrowseCategory(e.target.value as "all" | ReportCategory)
                }
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-xs text-zinc-100"
              >
                <option value="all">All Categories</option>
                <option value="electronics">Electronics</option>
                <option value="wallet_id">Wallet / ID</option>
                <option value="keys">Keys</option>
                <option value="bags">Bags</option>
                <option value="accessories">Accessories</option>
                <option value="books">Books</option>
                <option value="clothing">Clothing</option>
                <option value="other">Other</option>
              </select>

              <input
                type="text"
                value={browseQuery}
                onChange={(e) => setBrowseQuery(e.target.value)}
                placeholder="Search title, description, or location..."
                className="flex-1 min-w-[200px] rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-xs text-zinc-100 focus:border-amber-500 focus:outline-none"
              />
            </div>

            {loading ? (
              <p className="text-sm text-zinc-400">Loading reports...</p>
            ) : filteredBrowse.length === 0 ? (
              <div className="rounded-2xl border border-zinc-800 bg-zinc-900/40 p-10 text-center">
                <p className="text-sm text-zinc-400">
                  No reports match your current filters.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {filteredBrowse.map((item) => (
                  <ReportCard key={item.id} item={item} />
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
