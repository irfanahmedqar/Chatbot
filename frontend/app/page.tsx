"use client";

import Link from "next/link";
import { useState } from "react";
import { RecommendationBadge } from "@/components/RecommendationBadge";
import {
  createJob,
  evaluate,
  uploadCVs,
  type RankedCandidate,
} from "@/lib/api";

export default function HomePage() {
  const [title, setTitle] = useState("Senior Backend Engineer");
  const [description, setDescription] = useState(
    "Senior Backend Engineer role requiring Python, FastAPI, PostgreSQL, 3-5 years experience, OpenAI/LLM APIs, async programming. Build multi-agent AI recruitment SaaS. Bachelor's in CS preferred. Nice-to-have: React, Docker, Redis, vector DBs."
  );
  const [jobId, setJobId] = useState<string | null>(null);
  const [files, setFiles] = useState<FileList | null>(null);
  const [ranked, setRanked] = useState<RankedCandidate[]>([]);
  const [loading, setLoading] = useState("");
  const [error, setError] = useState("");

  async function handleCreateJob() {
    setError("");
    setLoading("Analyzing job description...");
    try {
      const res = await createJob(title, description);
      setJobId(res.job_id);
      setLoading("");
    } catch (e) {
      setError((e as Error).message);
      setLoading("");
    }
  }

  async function handleUpload() {
    if (!jobId || !files?.length) return;
    setError("");
    setLoading("Uploading CVs...");
    try {
      await uploadCVs(jobId, files);
      setLoading("");
    } catch (e) {
      setError((e as Error).message);
      setLoading("");
    }
  }

  async function handleEvaluate() {
    if (!jobId) return;
    setError("");
    setLoading("Running multi-agent evaluation pipeline...");
    try {
      const res = await evaluate(jobId);
      setRanked(res.ranked_candidates);
      setLoading("");
    } catch (e) {
      setError((e as Error).message);
      setLoading("");
    }
  }

  return (
    <main className="container">
      <h1 style={{ marginBottom: "0.5rem", fontSize: "1.75rem" }}>
        Multi-Agent AI Recruiter
      </h1>
      <p style={{ color: "var(--muted)", marginBottom: "2rem" }}>
        JD Analyst → CV Parser → 5 parallel evaluators → HR Decision → Ranking
      </p>

      {error && <div className="error">{error}</div>}
      {loading && <p className="loading">{loading}</p>}

      <div className="card">
        <h2 style={{ marginBottom: "1rem" }}>1. Job Description</h2>
        <div className="form-group">
          <label>Role Title</label>
          <input value={title} onChange={(e) => setTitle(e.target.value)} />
        </div>
        <div className="form-group">
          <label>Job Description (min 50 chars)</label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Paste full job description..."
          />
        </div>
        <button className="btn btn-primary" onClick={handleCreateJob} disabled={description.length < 50}>
          Create Job & Analyze JD
        </button>
        {jobId && (
          <p style={{ marginTop: "1rem", color: "var(--muted)" }}>
            Job ID: <code>{jobId}</code>
          </p>
        )}
      </div>

      <div className="card">
        <h2 style={{ marginBottom: "1rem" }}>2. Upload CVs</h2>
        <input
          type="file"
          multiple
          accept=".txt,.pdf,.docx,.md"
          onChange={(e) => setFiles(e.target.files)}
        />
        <div style={{ marginTop: "1rem" }}>
          <button
            className="btn btn-secondary"
            onClick={handleUpload}
            disabled={!jobId || !files?.length}
          >
            Upload CV Files
          </button>
        </div>
      </div>

      <div className="card">
        <h2 style={{ marginBottom: "1rem" }}>3. Run Evaluation</h2>
        <button
          className="btn btn-primary"
          onClick={handleEvaluate}
          disabled={!jobId}
        >
          Run Multi-Agent Pipeline
        </button>
      </div>

      {ranked.length > 0 && (
        <div className="card">
          <h2 style={{ marginBottom: "1rem" }}>Ranked Candidates</h2>
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>Name</th>
                <th>Score</th>
                <th>Recommendation</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {ranked.map((c) => (
                <tr key={c.id}>
                  <td>
                    #{c.rank}
                    {c.is_top_3 && (
                      <span className="badge badge-green" style={{ marginLeft: 8 }}>
                        Top 3
                      </span>
                    )}
                  </td>
                  <td>{c.name}</td>
                  <td>
                    <strong>{c.final_score}</strong>
                  </td>
                  <td>
                    <RecommendationBadge
                      recommendation={c.recommendation}
                      tier={c.tier}
                    />
                  </td>
                  <td>
                    <Link href={`/candidate/${c.id}`}>View Details →</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
