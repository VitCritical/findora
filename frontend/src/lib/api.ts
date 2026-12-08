import { supabase } from "./supabase";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string) || "http://localhost:8000";

export type ReportCategory =
  | "electronics"
  | "wallet_id"
  | "keys"
  | "bags"
  | "accessories"
  | "books"
  | "clothing"
  | "other";

export type ReportType = "lost" | "found";

export interface ReportItem {
  id: string;
  report_type: ReportType;
  user_id: string;
  title: string;
  description: string;
  private_details?: string | null;
  category: ReportCategory;
  location_zone: string;
  location_detail?: string | null;
  occurred_at: string;
  status: string;
  created_at: string;
  image_paths: string[];
}

export interface ReportCreatePayload {
  title: string;
  description: string;
  private_details?: string;
  category: ReportCategory;
  location_zone: string;
  location_detail?: string;
  occurred_at: string;
  image_paths: string[];
}

async function authHeaders(): Promise<Record<string, string>> {
  const {
    data: { session },
  } = await supabase.auth.getSession();
  if (!session?.access_token) {
    throw new Error("Not authenticated.");
  }
  return {
    "Content-Type": "application/json",
    Authorization: `Bearer ${session.access_token}`,
  };
}

export async function fetchMyReports(): Promise<ReportItem[]> {
  const res = await fetch(`${API_BASE}/api/reports/mine`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function browseReports(
  reportType?: ReportType
): Promise<ReportItem[]> {
  const qs = reportType ? `?report_type=${reportType}` : "";
  const res = await fetch(`${API_BASE}/api/reports/browse${qs}`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function createReport(
  type: ReportType,
  payload: ReportCreatePayload
): Promise<ReportItem> {
  const res = await fetch(`${API_BASE}/api/reports/${type}`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export interface MatchScoreBreakdown {
  attribute_score: number;
  semantic_score: number;
  location_score: number;
  time_score: number;
  total_score: number;
  matching_evidence: string[];
  conflicting_evidence: string[];
  conflict_flags: string[];
  evidence_label: string;
}

export interface MatchItem {
  id: string;
  match_score: number;
  score_breakdown: MatchScoreBreakdown;
  detective_explanation: string;
  status: string;
  created_at: string;
  is_claimant: boolean;
  lost_report: Partial<ReportItem>;
  found_report: Partial<ReportItem>;
}

export interface VerificationQuestion {
  id: string;
  question_index: number;
  question_text: string;
  claimant_answer?: string | null;
}

export interface VerificationSessionResponse {
  session_id: string;
  status: string;
  questions: VerificationQuestion[];
  agent_assessment?: {
    overall_recommendation: string;
    summary: string;
  };
}

export async function fetchMyMatches(): Promise<MatchItem[]> {
  const res = await fetch(`${API_BASE}/api/matches/mine`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function startVerification(
  matchId: string
): Promise<VerificationSessionResponse> {
  const res = await fetch(`${API_BASE}/api/verifications/start`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify({ match_id: matchId }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function submitVerificationAnswers(
  sessionId: string,
  answers: { question_id: string; answer: string }[]
): Promise<{
  session_id: string;
  evaluation: { overall_recommendation: string; summary: string };
}> {
  const res = await fetch(`${API_BASE}/api/verifications/${sessionId}/submit`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify({ answers }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: "user" | "admin";
}

export interface NotificationItem {
  id: string;
  match_id?: string | null;
  type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface AdminStats {
  lost_reports: number;
  found_reports: number;
  potential_matches: number;
  recovered_items: number;
  pending_reviews: number;
}

export interface AdminCase {
  match: {
    id: string;
    match_score: number;
    status: string;
    detective_explanation: string;
  };
  lost_report: ReportItem;
  found_report: ReportItem;
  verification_session: {
    id: string;
    status: string;
    agent_assessment?: { overall_recommendation?: string; summary?: string };
  } | null;
  verification_questions: {
    id: string;
    question_index: number;
    question_text: string;
    expected_evidence_hint: string;
    claimant_answer?: string | null;
  }[];
  recovery_record: {
    id: string;
    status: string;
    handover_method: string;
    handover_instructions?: string | null;
  } | null;
}

export async function fetchMe(): Promise<UserProfile> {
  const res = await fetch(`${API_BASE}/api/auth/me`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function updateMe(fullName: string): Promise<UserProfile> {
  const res = await fetch(`${API_BASE}/api/auth/me`, {
    method: "PATCH",
    headers: await authHeaders(),
    body: JSON.stringify({ full_name: fullName }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchNotifications(): Promise<NotificationItem[]> {
  const res = await fetch(`${API_BASE}/api/notifications`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function markNotificationRead(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/notifications/${id}/read`, {
    method: "POST",
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
}

export async function fetchAdminStats(): Promise<AdminStats> {
  const res = await fetch(`${API_BASE}/api/admin/stats`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchAdminCases(): Promise<AdminCase[]> {
  const res = await fetch(`${API_BASE}/api/admin/cases`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function submitAdminDecision(
  matchId: string,
  payload: {
    action: "approve" | "reject" | "dispute" | "complete";
    handover_method: "verified_meetup" | "campus_desk";
    handover_instructions: string;
    note: string;
  }
): Promise<void> {
  const res = await fetch(`${API_BASE}/api/admin/cases/${matchId}/decision`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
}

