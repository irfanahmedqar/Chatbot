"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ScoreRadar } from "@/components/ScoreRadar";
import { RecommendationBadge } from "@/components/RecommendationBadge";
import { getCandidate } from "@/lib/api";

const AGENT_LABELS: Record<string, string> = {
  skill_matching: "Skill Matching Agent",
  experience_evaluation: "Experience Evaluation Agent",
  education_qualification: "Education & Qualification Agent",
  project_evaluation: "Project Evaluation Agent",
  semantic_intelligence: "Semantic Intelligence Agent",
  hr_decision: "HR Decision Agent (Final)",
};

export default function CandidateDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (id) {
      getCandidate(id)
        .then(setData)
        .catch((e) => setError((e as Error).message));
    }
  }, [id]);

  if (error) return <main className="container"><div className="error">{error}</div></main>;
  if (!data) return <main className="container"><p className="loading">Loading candidate...</p></main>;

  const radar = data.radar_chart as { labels: string[]; values: number[]; max_values: number[] };
  const agents = data.agents as Record<string, Record<string, unknown>>;
  const hr = agents?.hr_decision || {};

  return (
    <main className="container">
      <h1 style={{ marginBottom: "0.5rem" }}>{String(data.name)}</h1>
      <div style={{ display: "flex", gap: "1rem", alignItems: "center", marginBottom: "2rem" }}>
        <span style={{ fontSize: "2rem", fontWeight: 800 }}>{String(data.final_score)}</span>
        <RecommendationBadge
          recommendation={String(data.recommendation)}
          tier={String(data.tier)}
        />
        {data.rank != null && (
          <span className="badge badge-purple">Rank #{String(data.rank)}</span>
        )}
      </div>

      <div className="card">
        <h2>HR Final Decision</h2>
        <p style={{ margin: "1rem 0", color: "var(--muted)" }}>{String(hr.summary || data.summary)}</p>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1.5rem" }}>
          <div>
            <h3 style={{ marginBottom: "0.5rem", color: "var(--green)" }}>Strengths</h3>
            <ul>
              {(hr.strengths as string[] || (data.strengths as string[]) || []).map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </div>
          <div>
            <h3 style={{ marginBottom: "0.5rem", color: "var(--red)" }}>Weaknesses</h3>
            <ul>
              {(hr.weaknesses as string[] || (data.weaknesses as string[]) || []).map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </div>
        </div>
        {(hr.risk_flags as string[] || []).length > 0 && (
          <div style={{ marginTop: "1rem" }}>
            <h3 style={{ color: "var(--yellow)" }}>Risk Flags</h3>
            <ul>
              {(hr.risk_flags as string[]).map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="card">
        <h2 style={{ marginBottom: "1rem" }}>Score Breakdown</h2>
        <ScoreRadar
          labels={radar?.labels || []}
          values={radar?.values || []}
          maxValues={radar?.max_values || []}
        />
      </div>

      <div className="card">
        <h2 style={{ marginBottom: "1rem" }}>Agent Outputs</h2>
        {Object.entries(agents || {}).map(([key, output]) => (
          <div key={key} className="agent-card">
            <h4>{AGENT_LABELS[key] || key}</h4>
            <pre className="json">{JSON.stringify(output, null, 2)}</pre>
          </div>
        ))}
      </div>

      {Array.isArray(data.models_used) && (
        <div className="card">
          <h2 style={{ marginBottom: "1rem" }}>Models Used</h2>
          <table>
            <thead>
              <tr>
                <th>Agent</th>
                <th>Model</th>
              </tr>
            </thead>
            <tbody>
              {(data.models_used as { agent: string; model_id: string }[]).map((row) => (
                <tr key={row.agent}>
                  <td>{row.agent}</td>
                  <td><code>{row.model_id}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.embedding_model != null && (
            <p style={{ marginTop: "0.75rem", color: "var(--muted)" }}>
              Embeddings: <code>{String(data.embedding_model)}</code>
            </p>
          )}
        </div>
      )}

      <div className="card">
        <h2>Explainable AI Report</h2>
        <pre className="json">
          {JSON.stringify(data.explainable_report, null, 2)}
        </pre>
      </div>
    </main>
  );
}
