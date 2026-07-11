"""Optional AI assistance via Groq's free API.

For image documents we ask a vision model whether the upload looks like the
expected document type and is legible. For PDFs we extract text and ask a text
model. The result is advisory only: it never blocks a submission. If Groq is
not configured or any error occurs, we return a 'skipped' status."""
from __future__ import annotations

import base64
import json
import mimetypes
from pathlib import Path

from .config import settings
from .document_config import DOC_BY_KEY

_PROMPT = (
    "You are an HR document-intake assistant. A candidate uploaded a file that "
    "should be: \"{label}\". {attest}\n"
    "Assess whether the file plausibly matches that document type and is legible. "
    "Respond with ONLY a JSON object, no prose, of the form:\n"
    '{{"status": "passed"|"warning"|"failed", "confidence": 0-100, '
    '"feedback": "one short sentence for the candidate"}}\n'
    "Use 'passed' if it clearly matches and is readable, 'warning' if it is "
    "readable but you are unsure it matches, and 'failed' if it is unreadable or "
    "clearly the wrong document."
)


def _result(status: str, confidence: int, feedback: str) -> dict:
    return {"status": status, "confidence": int(confidence), "feedback": feedback}


def _parse_json(text: str) -> dict | None:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text.split("\n", 1)[-1] if "\n" in text else text
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def _client():
    from groq import Groq
    return Groq(api_key=settings.GROQ_API_KEY)


def _extract_pdf_text(path: Path, max_chars: int = 6000) -> str:
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        chunks = []
        for page in reader.pages[:6]:
            chunks.append(page.extract_text() or "")
        return "\n".join(chunks)[:max_chars]
    except Exception:  # noqa: BLE001
        return ""


def validate_document(doc_type: str, file_path: Path) -> dict:
    """Returns {status, confidence, feedback}. Safe to call unconditionally."""
    meta = DOC_BY_KEY.get(doc_type)
    if not meta:
        return _result("skipped", 0, "Unknown document type.")
    if not settings.groq_configured:
        return _result("skipped", 0, "AI validation is disabled.")
    if not file_path.exists():
        return _result("skipped", 0, "File not found for validation.")

    attest = "It should be attested by a Gazetted Officer." if meta.get("attested") else ""
    prompt = _PROMPT.format(label=meta["label"], attest=attest)

    try:
        client = _client()
        suffix = file_path.suffix.lower()

        if suffix == ".pdf":
            text = _extract_pdf_text(file_path)
            if not text.strip():
                return _result("warning", 40,
                               "Could not read text from the PDF — please ensure it is a clear scan.")
            resp = client.chat.completions.create(
                model=settings.GROQ_TEXT_MODEL,
                messages=[{"role": "user",
                           "content": prompt + f"\n\nExtracted document text:\n{text}"}],
                temperature=0.1, max_tokens=200,
            )
        else:
            mime = mimetypes.guess_type(str(file_path))[0] or "image/jpeg"
            b64 = base64.b64encode(file_path.read_bytes()).decode("utf-8")
            resp = client.chat.completions.create(
                model=settings.GROQ_VISION_MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url",
                         "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                }],
                temperature=0.1, max_tokens=200,
            )

        content = resp.choices[0].message.content or ""
        data = _parse_json(content)
        if not data:
            return _result("skipped", 0, "AI response could not be parsed.")
        status = data.get("status", "skipped")
        if status not in {"passed", "warning", "failed"}:
            status = "skipped"
        return _result(status, data.get("confidence", 0),
                       str(data.get("feedback", ""))[:300])
    except Exception as exc:  # noqa: BLE001
        print(f"[ai] validation error: {exc}")
        return _result("skipped", 0, "AI validation unavailable right now.")
