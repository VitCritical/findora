import { useState, FormEvent } from "react";
import { Upload, Lock } from "lucide-react";
import { supabase } from "../lib/supabase";
import {
  createReport,
  ReportCategory,
  ReportItem,
  ReportType,
} from "../lib/api";

const CATEGORIES: { value: ReportCategory; label: string }[] = [
  { value: "electronics", label: "Electronics" },
  { value: "wallet_id", label: "Wallet / ID Card" },
  { value: "keys", label: "Keys" },
  { value: "bags", label: "Bags & Backpacks" },
  { value: "accessories", label: "Accessories" },
  { value: "books", label: "Books & Notes" },
  { value: "clothing", label: "Clothing" },
  { value: "other", label: "Other" },
];

interface Props {
  userId: string;
  onCreated: (item: ReportItem) => void;
}

export function ReportForm({ userId, onCreated }: Props) {
  const [reportType, setReportType] = useState<ReportType>("lost");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<ReportCategory>("electronics");
  const [locationZone, setLocationZone] = useState("");
  const [locationDetail, setLocationDetail] = useState("");
  const [occurredAt, setOccurredAt] = useState(
    new Date().toISOString().slice(0, 16)
  );
  const [description, setDescription] = useState("");
  const [privateDetails, setPrivateDetails] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      const uploadedPaths: string[] = [];
      for (const file of files.slice(0, 3)) {
        const ext = file.name.split(".").pop() || "jpg";
        const path = `${userId}/${crypto.randomUUID()}.${ext}`;
        const { error: uploadErr } = await supabase.storage
          .from("item-images")
          .upload(path, file, { upsert: false });
        if (uploadErr) throw uploadErr;
        uploadedPaths.push(path);
      }

      const created = await createReport(reportType, {
        title,
        description,
        private_details: privateDetails || undefined,
        category,
        location_zone: locationZone,
        location_detail: locationDetail || undefined,
        occurred_at: new Date(occurredAt).toISOString(),
        image_paths: uploadedPaths,
      });

      onCreated(created);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to submit report."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-6 space-y-5 max-w-2xl"
    >
      <div className="flex gap-2 p-1 rounded-xl bg-zinc-950 border border-zinc-800 w-fit">
        {(["lost", "found"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setReportType(t)}
            className={`px-4 py-1.5 rounded-lg text-xs font-semibold uppercase tracking-wide transition ${
              reportType === t
                ? "bg-amber-500 text-zinc-950"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            {t === "lost" ? "I Lost Something" : "I Found Something"}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-zinc-400 mb-1.5">
            Item Title
          </label>
          <input
            type="text"
            required
            minLength={3}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Black Sony Headphones"
            className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-zinc-400 mb-1.5">
            Category
          </label>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value as ReportCategory)}
            className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
          >
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-medium text-zinc-400 mb-1.5">
            Location Zone
          </label>
          <input
            type="text"
            required
            value={locationZone}
            onChange={(e) => setLocationZone(e.target.value)}
            placeholder="e.g., Main Library"
            className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-zinc-400 mb-1.5">
            Specific Spot (Optional)
          </label>
          <input
            type="text"
            value={locationDetail}
            onChange={(e) => setLocationDetail(e.target.value)}
            placeholder="e.g., 2nd floor desk"
            className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-zinc-400 mb-1.5">
            Date &amp; Time
          </label>
          <input
            type="datetime-local"
            required
            value={occurredAt}
            onChange={(e) => setOccurredAt(e.target.value)}
            className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
          />
        </div>
      </div>

      <div>
        <label className="block text-xs font-medium text-zinc-400 mb-1.5">
          Public Description
        </label>
        <textarea
          required
          minLength={10}
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Color, brand, general condition..."
          className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
        />
      </div>

      <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
        <label className="flex items-center gap-1.5 text-xs font-medium text-amber-400 mb-1.5">
          <Lock className="w-3.5 h-3.5" />
          Confidential Identifying Details (Never Shown Publicly)
        </label>
        <textarea
          rows={2}
          value={privateDetails}
          onChange={(e) => setPrivateDetails(e.target.value)}
          placeholder="e.g., Contents inside wallet, lockscreen photo, serial number, hidden sticker..."
          className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 focus:border-amber-500 focus:outline-none"
        />
      </div>

      <div>
        <label className="block text-xs font-medium text-zinc-400 mb-1.5">
          Photos (up to 3, max 5 MB each)
        </label>
        <label className="flex items-center justify-center gap-2 rounded-xl border border-dashed border-zinc-700 bg-zinc-950/60 p-4 cursor-pointer hover:border-amber-500/50 transition">
          <Upload className="w-4 h-4 text-zinc-400" />
          <span className="text-xs text-zinc-400">
            {files.length > 0
              ? `${files.length} file(s) selected`
              : "Click to select JPEG, PNG, or WebP"}
          </span>
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple
            className="hidden"
            onChange={(e) =>
              setFiles(Array.from(e.target.files || []).slice(0, 3))
            }
          />
        </label>
      </div>

      {error && (
        <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg p-2.5">
          {error}
        </p>
      )}

      <button
        type="submit"
        disabled={submitting}
        className="rounded-lg bg-amber-500 hover:bg-amber-400 text-zinc-950 font-semibold px-5 py-2.5 text-sm transition disabled:opacity-50"
      >
        {submitting ? "Submitting..." : `Submit ${reportType} Report`}
      </button>
    </form>
  );
}

