export type WorkMode = "remote" | "hybrid" | "onsite" | "any";

export interface UserProfileUpsert {
  full_name: string;
  email: string;
  phone: string | null;
  location: string | null;
  target_role: string;
  preferred_locations: string[];
  work_mode: WorkMode | null;
  years_experience: number;
  skills: string[];
  resume_text: string;
  default_answers: Record<string, string>;
}

export interface UserProfile extends UserProfileUpsert {
  id: string;
  updated_at: string;
}

export interface Job {
  id: string;
  source: string;
  url_hash: string;
  title: string;
  company: string;
  location: string | null;
  work_mode: string | null;
  apply_url: string;
  apply_type: string;
  jd_text: string;
  screening_questions: string[];
  status: string;
  match_score: number | null;
  embedding_score: number | null;
  extracted_reqs: Record<string, unknown> | null;
  matched_skills: string[];
  missing_skills: string[];
  match_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface ApplicationRow {
  id: string;
  job_id: string;
  profile_id: string;
  cover_note: string | null;
  tailored_summary: string | null;
  tailored_bullets: string[];
  answers: Record<string, string>;
  tailored_resume_path: string | null;
  user_approved: boolean;
  status: string;
  submission_result: string | null;
  screenshot_path: string | null;
  updated_at: string;
}

export interface AgentRun {
  id: string;
  job_id: string | null;
  agent_name: string;
  action: string;
  model_name: string | null;
  status: string;
  prompt_tokens: number;
  eval_tokens: number;
  duration_ms: number;
  error_message: string | null;
  meta: Record<string, unknown>;
  created_at: string;
}

export interface SearchRunResponse {
  inserted_count: number;
  skipped_duplicates: number;
  sources_checked: string[];
  inserted_job_ids: string[];
  errors: string[];
}

export interface SubmitResponse {
  job_id: string;
  status: string;
  apply_type: string;
  submission_result: string;
  screenshot_path: string | null;
  draft_path: string | null;
  callback_warnings: string[];
}

export interface AiHealthResponse {
  status: string;
  ollama_url?: string;
  llm_model?: string;
  embed_model?: string;
  models_available?: string[];
  error?: string;
}

export interface AnalyzeAndPrepareResponse {
  analysis: {
    analyzed_count: number;
    matched_count: number;
    rejected_count: number;
    refined_triggered: boolean;
  };
  preparation: {
    prepared_count: number;
    failed_count: number;
  };
}
