import type {
  AgentRun,
  AiHealthResponse,
  AnalyzeAndPrepareResponse,
  ApplicationRow,
  Job,
  SearchRunResponse,
  SubmitResponse,
  UserProfile,
  UserProfileUpsert,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const data = await res.json();
      if (data && typeof data.detail === "string") {
        msg = data.detail;
      } else if (data && Array.isArray(data.detail)) {
        msg = data.detail.map((d: { msg?: string }) => d.msg ?? JSON.stringify(d)).join("; ");
      }
    } catch {
      // keep default message
    }
    throw new ApiError(res.status, msg);
  }

  return (await res.json()) as T;
}

export const getBackendHealth = () => request<{ status: string }>("/api/health");
export const getAiHealth = () => request<AiHealthResponse>("/api/ai/health");

export const getProfile = () => request<UserProfile | null>("/api/profile");
export const saveProfile = (payload: UserProfileUpsert) =>
  request<UserProfile>("/api/profile", {
    method: "PUT",
    body: JSON.stringify(payload),
  });

export const listJobs = (params?: { status?: string; minScore?: number }) => {
  const qs = new URLSearchParams();
  if (params?.status && params.status !== "ALL") qs.set("status", params.status);
  if (params?.minScore !== undefined && params.minScore > 0) {
    qs.set("min_score", String(params.minScore));
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return request<Job[]>(`/api/jobs${suffix}`);
};

export const runSearch = (payload: {
  query?: string | null;
  sources: ("mock_portal" | "arbeitnow")[];
  filter_by_query: boolean;
  max_results: number;
}) =>
  request<SearchRunResponse>("/api/search/run", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const analyzeAndPrepare = (maxToPrepare = 10) =>
  request<AnalyzeAndPrepareResponse>("/api/ai/analyze-and-prepare", {
    method: "POST",
    body: JSON.stringify({
      profile_id: "default_user",
      max_to_prepare: maxToPrepare,
      auto_refine_if_low: true,
    }),
  });

export const prepareJobs = (jobIds: string[]) =>
  request<{ prepared_count: number; failed_count: number }>("/api/ai/prepare", {
    method: "POST",
    body: JSON.stringify({ profile_id: "default_user", job_ids: jobIds }),
  });

export const listApplications = () => request<ApplicationRow[]>("/api/apply/applications");

export const seedDemo = () =>
  request<{
    ok: boolean;
    profile_id: string;
    job_id: string;
    application_id: string;
    status: string;
  }>("/api/apply/seed-demo", { method: "POST" });

export const approveApplication = (jobId: string) =>
  request<{ job_id: string; status: string; user_approved: boolean }>(
    `/api/apply/${encodeURIComponent(jobId)}/approve`,
    { method: "POST" }
  );

export const skipApplication = (jobId: string) =>
  request<{ job_id: string; status: string }>(
    `/api/apply/${encodeURIComponent(jobId)}/skip`,
    { method: "POST" }
  );

export const submitApplication = (jobId: string, headless: boolean) =>
  request<SubmitResponse>(`/api/apply/${encodeURIComponent(jobId)}/submit`, {
    method: "POST",
    body: JSON.stringify({ headless }),
  });

export const listAgentRuns = (params?: { agentName?: string; jobId?: string }) => {
  const qs = new URLSearchParams();
  if (params?.agentName && params.agentName !== "ALL") qs.set("agent_name", params.agentName);
  if (params?.jobId?.trim()) qs.set("job_id", params.jobId.trim());
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return request<AgentRun[]>(`/api/agent-runs${suffix}`);
};
