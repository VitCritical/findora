-- ============================================================================
-- The Lost & Found Detective - Initial Database Schema (Phase 1)
-- Target: Supabase PostgreSQL + pgvector + RLS + Storage
-- ============================================================================

-- 1. Extensions
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Utility Trigger for updated_at
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

-- ============================================================================
-- 3. Core Tables
-- ============================================================================

-- 3.1 Profiles (extends auth.users)
CREATE TABLE IF NOT EXISTS public.profiles (
  id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email text NOT NULL,
  full_name text,
  role text NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
  created_at timestamptz NOT NULL DEFAULT now()
);

-- Automatically create a profile row when a new user signs up in Supabase Auth
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  INSERT INTO public.profiles (id, email, full_name, role)
  VALUES (
    NEW.id,
    COALESCE(NEW.email, ''),
    COALESCE(NEW.raw_user_meta_data->>'full_name', ''),
    'user'
  )
  ON CONFLICT (id) DO NOTHING;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- 3.2 Lost Reports
CREATE TABLE IF NOT EXISTS public.lost_reports (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  title text NOT NULL,
  description text NOT NULL,
  private_details text,
  category text NOT NULL CHECK (
    category IN ('electronics', 'wallet_id', 'keys', 'bags', 'accessories', 'books', 'clothing', 'other')
  ),
  location_zone text NOT NULL,
  location_detail text,
  occurred_at timestamptz NOT NULL,
  extracted_attributes jsonb NOT NULL DEFAULT '{}'::jsonb,
  canonical_summary text,
  embedding vector(768),
  status text NOT NULL DEFAULT 'open' CHECK (
    status IN ('open', 'matched', 'in_verification', 'recovered', 'closed')
  ),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

DROP TRIGGER IF EXISTS trg_lost_reports_updated_at ON public.lost_reports;
CREATE TRIGGER trg_lost_reports_updated_at
  BEFORE UPDATE ON public.lost_reports
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3.3 Found Reports
CREATE TABLE IF NOT EXISTS public.found_reports (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  title text NOT NULL,
  description text NOT NULL,
  private_details text,
  category text NOT NULL CHECK (
    category IN ('electronics', 'wallet_id', 'keys', 'bags', 'accessories', 'books', 'clothing', 'other')
  ),
  location_zone text NOT NULL,
  location_detail text,
  occurred_at timestamptz NOT NULL,
  extracted_attributes jsonb NOT NULL DEFAULT '{}'::jsonb,
  canonical_summary text,
  embedding vector(768),
  status text NOT NULL DEFAULT 'open' CHECK (
    status IN ('open', 'matched', 'in_verification', 'recovered', 'closed')
  ),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

DROP TRIGGER IF EXISTS trg_found_reports_updated_at ON public.found_reports;
CREATE TRIGGER trg_found_reports_updated_at
  BEFORE UPDATE ON public.found_reports
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3.4 Item Images
CREATE TABLE IF NOT EXISTS public.item_images (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  lost_report_id uuid REFERENCES public.lost_reports(id) ON DELETE CASCADE,
  found_report_id uuid REFERENCES public.found_reports(id) ON DELETE CASCADE,
  storage_path text NOT NULL,
  vision_analysis jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT chk_item_images_exactly_one_report CHECK (
    (lost_report_id IS NOT NULL AND found_report_id IS NULL)
    OR (lost_report_id IS NULL AND found_report_id IS NOT NULL)
  )
);

-- 3.5 Potential Matches
CREATE TABLE IF NOT EXISTS public.potential_matches (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  lost_report_id uuid NOT NULL REFERENCES public.lost_reports(id) ON DELETE CASCADE,
  found_report_id uuid NOT NULL REFERENCES public.found_reports(id) ON DELETE CASCADE,
  match_score numeric(5,4) NOT NULL CHECK (match_score >= 0 AND match_score <= 1),
  score_breakdown jsonb NOT NULL DEFAULT '{}'::jsonb,
  detective_explanation text NOT NULL,
  status text NOT NULL DEFAULT 'pending' CHECK (
    status IN ('pending', 'verifying', 'verified', 'rejected', 'disputed', 'recovered')
  ),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (lost_report_id, found_report_id)
);

-- 3.6 Verification Sessions
CREATE TABLE IF NOT EXISTS public.verification_sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  match_id uuid NOT NULL REFERENCES public.potential_matches(id) ON DELETE CASCADE,
  claimant_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  status text NOT NULL DEFAULT 'awaiting_answers' CHECK (
    status IN (
      'awaiting_answers',
      'under_review',
      'recommended_approve',
      'needs_info',
      'suspicious',
      'admin_approved',
      'admin_rejected'
    )
  ),
  agent_assessment jsonb NOT NULL DEFAULT '{}'::jsonb,
  attempt_count int NOT NULL DEFAULT 1 CHECK (attempt_count >= 1),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

DROP TRIGGER IF EXISTS trg_verification_sessions_updated_at ON public.verification_sessions;
CREATE TRIGGER trg_verification_sessions_updated_at
  BEFORE UPDATE ON public.verification_sessions
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3.7 Verification Questions (expected_evidence_hint is strictly backend-only)
CREATE TABLE IF NOT EXISTS public.verification_questions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id uuid NOT NULL REFERENCES public.verification_sessions(id) ON DELETE CASCADE,
  question_index int NOT NULL CHECK (question_index >= 0),
  question_text text NOT NULL,
  expected_evidence_hint text NOT NULL,
  claimant_answer text,
  evaluation_result jsonb,
  answered_at timestamptz
);

-- 3.8 Recovery Records
CREATE TABLE IF NOT EXISTS public.recovery_records (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  match_id uuid NOT NULL UNIQUE REFERENCES public.potential_matches(id) ON DELETE CASCADE,
  approved_by uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
  handover_method text NOT NULL DEFAULT 'verified_meetup' CHECK (
    handover_method IN ('verified_meetup', 'campus_desk')
  ),
  handover_instructions text,
  status text NOT NULL DEFAULT 'pending_approval' CHECK (
    status IN ('pending_approval', 'approved_for_handover', 'completed', 'cancelled', 'disputed')
  ),
  audit_trail jsonb NOT NULL DEFAULT '[]'::jsonb,
  completed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 3.9 Notifications
CREATE TABLE IF NOT EXISTS public.notifications (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  match_id uuid REFERENCES public.potential_matches(id) ON DELETE SET NULL,
  type text NOT NULL,
  title text NOT NULL,
  message text NOT NULL,
  is_read boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 3.10 Agent Execution Logs
CREATE TABLE IF NOT EXISTS public.agent_execution_logs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  agent_name text NOT NULL CHECK (agent_name IN ('detective', 'investigation', 'recovery')),
  workflow_run_id text NOT NULL,
  report_id uuid,
  match_id uuid,
  status text NOT NULL CHECK (status IN ('started', 'completed', 'failed')),
  input_summary jsonb,
  output_summary jsonb,
  error_message text,
  duration_ms int,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- ============================================================================
-- 4. Indexes & Vector Search
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_lost_reports_embedding
  ON public.lost_reports USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_found_reports_embedding
  ON public.found_reports USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_lost_reports_filter
  ON public.lost_reports (status, category, occurred_at DESC);

CREATE INDEX IF NOT EXISTS idx_found_reports_filter
  ON public.found_reports (status, category, occurred_at DESC);

CREATE INDEX IF NOT EXISTS idx_notifications_user_unread
  ON public.notifications (user_id, is_read, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_agent_logs_run
  ON public.agent_execution_logs (workflow_run_id, created_at DESC);

-- Vector similarity search RPCs (called by backend service role)
CREATE OR REPLACE FUNCTION public.match_found_reports(
  query_embedding vector(768),
  match_count int DEFAULT 15,
  filter_category text DEFAULT NULL
)
RETURNS TABLE (
  id uuid,
  user_id uuid,
  title text,
  description text,
  category text,
  location_zone text,
  location_detail text,
  occurred_at timestamptz,
  extracted_attributes jsonb,
  canonical_summary text,
  status text,
  similarity float
)
LANGUAGE sql
STABLE
AS $$
  SELECT
    f.id,
    f.user_id,
    f.title,
    f.description,
    f.category,
    f.location_zone,
    f.location_detail,
    f.occurred_at,
    f.extracted_attributes,
    f.canonical_summary,
    f.status,
    1 - (f.embedding <=> query_embedding) AS similarity
  FROM public.found_reports f
  WHERE f.status IN ('open', 'matched')
    AND f.embedding IS NOT NULL
    AND (filter_category IS NULL OR f.category = filter_category)
  ORDER BY f.embedding <=> query_embedding
  LIMIT match_count;
$$;

CREATE OR REPLACE FUNCTION public.match_lost_reports(
  query_embedding vector(768),
  match_count int DEFAULT 15,
  filter_category text DEFAULT NULL
)
RETURNS TABLE (
  id uuid,
  user_id uuid,
  title text,
  description text,
  category text,
  location_zone text,
  location_detail text,
  occurred_at timestamptz,
  extracted_attributes jsonb,
  canonical_summary text,
  status text,
  similarity float
)
LANGUAGE sql
STABLE
AS $$
  SELECT
    l.id,
    l.user_id,
    l.title,
    l.description,
    l.category,
    l.location_zone,
    l.location_detail,
    l.occurred_at,
    l.extracted_attributes,
    l.canonical_summary,
    l.status,
    1 - (l.embedding <=> query_embedding) AS similarity
  FROM public.lost_reports l
  WHERE l.status IN ('open', 'matched')
    AND l.embedding IS NOT NULL
    AND (filter_category IS NULL OR l.category = filter_category)
  ORDER BY l.embedding <=> query_embedding
  LIMIT match_count;
$$;

-- ============================================================================
-- 5. Row Level Security (RLS)
-- ============================================================================

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lost_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.found_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.item_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.potential_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.verification_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.verification_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.recovery_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_execution_logs ENABLE ROW LEVEL SECURITY;

-- Profiles: users can view & update their own profile (cannot escalate role)
CREATE POLICY "Users can view own profile"
  ON public.profiles FOR SELECT
  USING (auth.uid() = id);

CREATE POLICY "Users can update own profile name"
  ON public.profiles FOR UPDATE
  USING (auth.uid() = id)
  WITH CHECK (auth.uid() = id AND role = (SELECT role FROM public.profiles WHERE id = auth.uid()));

-- Lost & Found Reports: users can CRUD only their own reports directly.
-- Cross-user search & matching are mediated by FastAPI so private_details never leak.
CREATE POLICY "Users manage own lost reports"
  ON public.lost_reports FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users manage own found reports"
  ON public.found_reports FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- Item Images: users manage images belonging to their own reports
CREATE POLICY "Users manage own item images"
  ON public.item_images FOR ALL
  USING (
    EXISTS (SELECT 1 FROM public.lost_reports lr WHERE lr.id = lost_report_id AND lr.user_id = auth.uid())
    OR EXISTS (SELECT 1 FROM public.found_reports fr WHERE fr.id = found_report_id AND fr.user_id = auth.uid())
  );

-- Potential Matches: users can view matches involving their reports
CREATE POLICY "Users view matches for own reports"
  ON public.potential_matches FOR SELECT
  USING (
    EXISTS (SELECT 1 FROM public.lost_reports lr WHERE lr.id = lost_report_id AND lr.user_id = auth.uid())
    OR EXISTS (SELECT 1 FROM public.found_reports fr WHERE fr.id = found_report_id AND fr.user_id = auth.uid())
  );

-- Verification Sessions: claimants can view their own sessions
CREATE POLICY "Claimants view own verification sessions"
  ON public.verification_sessions FOR SELECT
  USING (auth.uid() = claimant_id);

-- Verification Questions & Agent Execution Logs:
-- Intentionally NO direct client SELECT policies; FastAPI serves sanitized DTOs
-- so expected_evidence_hint and internal logs are never exposed to clients.

-- Recovery Records: involved users can view their recovery records
CREATE POLICY "Users view own recovery records"
  ON public.recovery_records FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM public.potential_matches pm
      LEFT JOIN public.lost_reports lr ON lr.id = pm.lost_report_id
      LEFT JOIN public.found_reports fr ON fr.id = pm.found_report_id
      WHERE pm.id = match_id AND (lr.user_id = auth.uid() OR fr.user_id = auth.uid())
    )
  );

-- Notifications: users can view and mark-read their own notifications
CREATE POLICY "Users manage own notifications"
  ON public.notifications FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- ============================================================================
-- 6. Supabase Storage Bucket & Policies (item-images)
-- ============================================================================

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
  'item-images',
  'item-images',
  false,
  5242880, -- 5 MB
  ARRAY['image/jpeg', 'image/png', 'image/webp']
)
ON CONFLICT (id) DO NOTHING;

CREATE POLICY "Authenticated users upload to own folder"
  ON storage.objects FOR INSERT
  TO authenticated
  WITH CHECK (
    bucket_id = 'item-images'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

CREATE POLICY "Users read own uploaded images"
  ON storage.objects FOR SELECT
  TO authenticated
  USING (
    bucket_id = 'item-images'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

CREATE POLICY "Users delete own uploaded images"
  ON storage.objects FOR DELETE
  TO authenticated
  USING (
    bucket_id = 'item-images'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

