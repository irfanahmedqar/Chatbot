"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { RecommendationBadge } from "@/components/RecommendationBadge";
import { getDashboard, type RankedCandidate } from "@/lib/api";

export default function DashboardPage() {
  const [data, setData] = useState<Awaited<ReturnType<typeof getDashboard>> | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getDashboard()
      .then(setData)
      .catch((e) => setError((e as Error).message));
  }, []);

  if (error) return <main className="container"><div className="error">{error}</div></main>;
  if (!data) return <main className="container"><p className="loading">Loading analytics...</p></main>;

  return (
    <main className="container">
      <h1 style={{ marginBottom: "2rem" }}>Hiring Analytics Dashboard</h1>
      <p style={{ color: "var(--muted)", marginBottom: "1.5rem", fontSize: "0.9rem" }}>
        Models: Qwen2.5 7B (JD/Skill/Experience) · Mistral 7B (CV/Projects) · LLaMA 3.1 8B (HR) · BGE-small embeddings
      </p>

      <div className="grid-3" style={{ marginBottom: "2rem" }}>
        <div className="card">
          <div className="stat-value">{data.total_jobs}</div>
          <div className="stat-label">Total Jobs</div>
        </div>
        <div className="card">
          <div className="stat-value">{data.total_candidates}</div>
          <div className="stat-label">Candidates Evaluated</div>
        </div>
        <div className="card">
          <div className="stat-value">{data.average_score}</div>
          <div className="stat-label">Average Score</div>
        </div>
      </div>

      <div className="card">
        <h2 style={{ marginBottom: "1rem" }}>Hiring Distribution</h2>
        <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap" }}>
          {Object.entries(data.hiring_distribution).map(([rec, count]) => (
            <div key={rec}>
              <RecommendationBadge recommendation={rec} />
              <span style={{ marginLeft: 8 }}>{count}</span>
            </div>
          ))}
          {Object.keys(data.hiring_distribution).length === 0 && (
            <p className="loading">No evaluations yet</p>
          )}
        </div>
      </div>

      <div className="card">
        <h2 style={{ marginBottom: "1rem" }}>Skill Gap Analysis</h2>
        <ul>
          {data.skill_gap_analysis.map((g) => (
            <li key={g.skill} style={{ marginBottom: "0.5rem" }}>
              <strong>{g.skill}</strong> — missing in {g.count} candidate(s)
            </li>
          ))}
          {data.skill_gap_analysis.length === 0 && (
            <p className="loading">No skill gaps recorded yet</p>
          )}
        </ul>
      </div>

      <div className="card">
        <h2 style={{ marginBottom: "1rem" }}>Top Candidates</h2>
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Score</th>
              <th>Recommendation</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {data.top_candidates.map((c: RankedCandidate) => (
              <tr key={c.id}>
                <td>{c.name}</td>
                <td>{c.final_score}</td>
                <td>
                  <RecommendationBadge recommendation={c.recommendation} tier={c.tier} />
                </td>
                <td>
                  <Link href={`/candidate/${c.id}`}>Details</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}
