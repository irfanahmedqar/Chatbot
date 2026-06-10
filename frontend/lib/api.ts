const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(options?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...options?.headers,
    },
  });
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || res.statusText);
  }
  return res.json();
}

export interface RankedCandidate {
  id: string;
  name: string;
  final_score: number;
  recommendation: string;
  rank?: number;
  tier?: string;
  is_top_3?: boolean;
}

export async function createJob(title: string, description: string) {
  return request<{ job_id: string; status: string; jd_structure: Record<string, unknown> }>(
    "/create-job",
    { method: "POST", body: JSON.stringify({ title, description }) }
  );
}

export async function uploadCVs(jobId: string, files: FileList) {
  const form = new FormData();
  form.append("job_id", jobId);
  for (let i = 0; i < files.length; i++) {
    form.append("files", files[i]);
  }
  return request<{ job_id: string; uploaded: { candidate_id: string; filename: string }[]; count: number }>(
    "/upload-cvs",
    { method: "POST", body: form }
  );
}

export async function evaluate(jobId: string) {
  return request<{ job_id: string; ranked_candidates: RankedCandidate[] }>("/evaluate", {
    method: "POST",
    body: JSON.stringify({ job_id: jobId }),
  });
}

export async function getCandidate(id: string) {
  return request<Record<string, unknown>>(`/candidate/${id}`);
}

export async function getDashboard() {
  return request<{
    total_jobs: number;
    total_candidates: number;
    average_score: number;
    hiring_distribution: Record<string, number>;
    skill_gap_analysis: { skill: string; count: number }[];
    top_candidates: RankedCandidate[];
  }>("/dashboard");
}
