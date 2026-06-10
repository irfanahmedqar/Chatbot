"""Run end-to-end demo against local API (mock LLM works without OpenAI key)."""

import asyncio
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
API = "http://localhost:8000/api/v1"


async def main() -> None:
    async with httpx.AsyncClient(timeout=120.0) as client:
        jd = (ROOT / "examples" / "job_description.txt").read_text(encoding="utf-8")
        r = await client.post(
            f"{API}/create-job",
            json={"title": "Senior Backend Engineer", "description": jd},
        )
        r.raise_for_status()
        job_id = r.json()["job_id"]
        print(f"Created job: {job_id}")

        cv_dir = ROOT / "examples" / "cvs"
        files = []
        for p in cv_dir.glob("*.txt"):
            files.append(("files", (p.name, p.read_bytes(), "text/plain")))
        r = await client.post(f"{API}/upload-cvs", data={"job_id": job_id}, files=files)
        r.raise_for_status()
        print(f"Uploaded {r.json()['count']} CVs")

        r = await client.post(f"{API}/evaluate", json={"job_id": job_id})
        r.raise_for_status()
        ranked = r.json()["ranked_candidates"]
        print("\n=== RANKED CANDIDATES ===")
        for c in ranked:
            print(f"  #{c.get('rank')} {c['name']}: {c['final_score']} — {c['recommendation']} ({c.get('tier')})")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.ConnectError:
        print("Start backend first: docker compose up -d backend", file=sys.stderr)
        sys.exit(1)
