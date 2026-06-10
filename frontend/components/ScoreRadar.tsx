"use client";

import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
} from "recharts";

interface Props {
  labels: string[];
  values: number[];
  maxValues: number[];
}

export function ScoreRadar({ labels, values, maxValues }: Props) {
  const data = labels.map((label, i) => ({
    subject: label,
    score: values[i] ?? 0,
    fullMark: maxValues[i] ?? 100,
  }));

  return (
    <ResponsiveContainer width="100%" height={280}>
      <RadarChart data={data}>
        <PolarGrid stroke="#2d3f56" />
        <PolarAngleAxis dataKey="subject" tick={{ fill: "#8b9cb3", fontSize: 12 }} />
        <PolarRadiusAxis angle={30} domain={[0, "auto"]} tick={{ fill: "#8b9cb3" }} />
        <Radar
          name="Score"
          dataKey="score"
          stroke="#3b82f6"
          fill="#3b82f6"
          fillOpacity={0.4}
        />
      </RadarChart>
    </ResponsiveContainer>
  );
}
