export function RecommendationBadge({
  recommendation,
  tier,
}: {
  recommendation: string;
  tier?: string;
}) {
  const t =
    tier ||
    (recommendation === "Strong Hire"
      ? "green"
      : recommendation === "Hire"
        ? "yellow"
        : recommendation === "Maybe"
          ? "yellow"
          : "red");

  const cls =
    t === "green" ? "badge-green" : t === "yellow" ? "badge-yellow" : "badge-red";

  return <span className={`badge ${cls}`}>{recommendation}</span>;
}
