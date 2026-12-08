import { useEffect, useState } from "react";
import { Bell, Check } from "lucide-react";
import {
  fetchNotifications,
  markNotificationRead,
  NotificationItem,
} from "../lib/api";

interface Props {
  onCountChange?: (unread: number) => void;
}

export function NotificationsView({ onCountChange }: Props) {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);

  async function load() {
    try {
      const data = await fetchNotifications();
      setItems(data);
      onCountChange?.(data.filter((n) => !n.is_read).length);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleRead(id: string) {
    await markNotificationRead(id);
    const updated = items.map((n) => (n.id === id ? { ...n, is_read: true } : n));
    setItems(updated);
    onCountChange?.(updated.filter((n) => !n.is_read).length);
  }

  if (loading) {
    return <p className="text-sm text-zinc-400">Loading notifications...</p>;
  }

  if (items.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-800 bg-zinc-900/40 p-10 text-center">
        <p className="text-sm text-zinc-400">No notifications yet.</p>
      </div>
    );
  }

  return (
    <div className="space-y-3 max-w-3xl">
      {items.map((n) => (
        <div
          key={n.id}
          className={`rounded-xl border p-4 flex items-start justify-between gap-4 ${
            n.is_read
              ? "border-zinc-800/70 bg-zinc-900/30 text-zinc-400"
              : "border-amber-500/30 bg-amber-500/5 text-zinc-100"
          }`}
        >
          <div className="flex items-start gap-3">
            <Bell
              className={`w-4 h-4 mt-0.5 ${
                n.is_read ? "text-zinc-500" : "text-amber-400"
              }`}
            />
            <div>
              <h4 className="text-sm font-medium">{n.title}</h4>
              <p className="text-xs text-zinc-400 mt-1">{n.message}</p>
            </div>
          </div>
          {!n.is_read && (
            <button
              onClick={() => handleRead(n.id)}
              className="inline-flex items-center gap-1 text-xs text-amber-400 hover:text-amber-300 shrink-0"
            >
              <Check className="w-3.5 h-3.5" />
              Mark read
            </button>
          )}
        </div>
      ))}
    </div>
  );
}

