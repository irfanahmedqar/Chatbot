"""End-to-end smoke test. Uses a temp DB + upload dir so it leaves no trace."""
import io
import os
import tempfile

tmp = tempfile.mkdtemp(prefix="qarshi_smoke_")
os.environ["DATABASE_URL"] = f"sqlite:///{tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{tmp}/uploads"
os.environ["SECRET_KEY"] = "smoke-test-secret"
os.environ["BASE_URL"] = "http://testserver"
# No SMTP / Google / Groq -> everything degrades gracefully.

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.database import SessionLocal
from app.models import User
from app.security import create_email_verification_token
from app.document_config import REQUIRED_KEYS

def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (240, 240, 240)).save(buf, format="PNG")
    return buf.getvalue()

failures = []
def check(name, cond):
    print(("  PASS " if cond else "  FAIL ") + name)
    if not cond:
        failures.append(name)

with TestClient(app) as c:
    # 1. Health
    r = c.get("/api/health")
    check("health 200", r.status_code == 200)
    check("health reports degraded integrations",
          r.json()["smtp"] is False and r.json()["ai"] is False)

    # 2. Document config
    r = c.get("/api/document-config")
    check("document-config has 3 categories", len(r.json()["categories"]) == 3)

    # 3. Signup
    r = c.post("/api/auth/signup", json={
        "full_name": "Ayesha Khan", "email": "ayesha@example.com", "password": "Passw0rd!"})
    check("signup 201", r.status_code == 201)

    # 4. Login blocked before verification
    r = c.post("/api/auth/login", json={"email": "ayesha@example.com", "password": "Passw0rd!"})
    check("login blocked before email verify (403)", r.status_code == 403)

    # 5. Verify email (simulate clicking the link)
    db = SessionLocal()
    uid = db.query(User).filter(User.email == "ayesha@example.com").first().id
    db.close()
    token = create_email_verification_token(uid)
    r = c.get(f"/api/auth/verify-email?token={token}")
    check("verify-email 200", r.status_code == 200 and "Email confirmed" in r.text)

    # 6. Login now works
    r = c.post("/api/auth/login", json={"email": "ayesha@example.com", "password": "Passw0rd!"})
    check("login after verify 200", r.status_code == 200)
    cand_tok = r.json()["access_token"]
    ch = {"Authorization": f"Bearer {cand_tok}"}
    check("role is candidate", r.json()["role"] == "candidate")

    # 7. Progress starts empty
    r = c.get("/api/documents/progress", headers=ch)
    check("progress starts at 0%", r.json()["percent"] == 0 and r.json()["can_apply"] is False)

    # 8. Cannot apply yet
    r = c.post("/api/verification/apply", headers=ch)
    check("apply blocked when incomplete (400)", r.status_code == 400)

    # 9. Upload every required document
    for key in REQUIRED_KEYS:
        r = c.post(f"/api/documents/upload/{key}", headers=ch,
                   files={"file": (f"{key}.png", png_bytes(), "image/png")})
        if r.status_code != 201:
            check(f"upload {key}", False)
    r = c.get("/api/documents/progress", headers=ch)
    check("progress 100% after uploads", r.json()["percent"] == 100)
    check("can_apply true", r.json()["can_apply"] is True)
    check("AI status skipped (no key)",
          all(f["ai_status"] == "skipped" for d in r.json()["documents"] for f in d["files"]))

    # 10. Bad extension rejected
    r = c.post("/api/documents/upload/cnic", headers=ch,
               files={"file": ("evil.exe", b"nope", "application/octet-stream")})
    check("bad extension rejected (400)", r.status_code == 400)

    # 11. Apply for verification -> compiles PDF + emails HR (to outbox)
    r = c.post("/api/verification/apply", headers=ch)
    check("apply 200", r.status_code == 200)
    r = c.get("/api/documents/progress", headers=ch)
    check("status now submitted", r.json()["submission_status"] == "submitted")

    # Confirm the compiled PDF actually exists and is a valid PDF
    import glob
    from pypdf import PdfReader
    pdfs = glob.glob(f"{tmp}/uploads/_compiled/*.pdf")
    check("compiled PDF created", len(pdfs) == 1)
    if pdfs:
        reader = PdfReader(pdfs[0])
        check("compiled PDF has pages", len(reader.pages) > 1)
    emls = glob.glob(f"{tmp}/uploads/_outbox/*.eml")
    check("HR notification written to outbox", any("Verification_request" in e or "erification" in e for e in emls))

    # 12. HR login (seed account)
    r = c.post("/api/auth/login", json={"email": "hr@qarshi.com", "password": "ChangeMe#123"})
    check("HR seed login 200", r.status_code == 200 and r.json()["role"] == "hr")
    hr_tok = r.json()["access_token"]
    hh = {"Authorization": f"Bearer {hr_tok}"}

    # 13. Candidate cannot access HR queue
    r = c.get("/api/verification/queue", headers=ch)
    check("candidate blocked from HR queue (403)", r.status_code == 403)

    # 14. HR queue + open request
    r = c.get("/api/verification/queue", headers=hh)
    check("HR queue has 1 item", len(r.json()) == 1)
    req_id = r.json()[0]["id"]
    r = c.get(f"/api/verification/{req_id}", headers=hh)
    check("opening marks under_review", r.json()["status"] == "under_review")
    r = c.get(f"/api/verification/{req_id}/documents", headers=hh)
    check("HR sees all documents", len(r.json()) == len(REQUIRED_KEYS))

    # 15. HR downloads compiled PDF
    r = c.get(f"/api/verification/{req_id}/pdf", headers=hh)
    check("HR PDF download 200", r.status_code == 200 and r.headers["content-type"] == "application/pdf")

    # 16. HR requests changes
    r = c.post(f"/api/verification/{req_id}/note", headers=hh,
               json={"body": "CNIC copy is not attested. Please re-upload.", "decision": "changes_requested"})
    check("HR note w/ changes_requested 200", r.status_code == 200 and r.json()["status"] == "changes_requested")

    # 17. Candidate status reflects it
    r = c.get("/api/documents/progress", headers=ch)
    check("candidate status = changes_requested", r.json()["submission_status"] == "changes_requested")
    check("candidate can edit again", r.json()["can_apply"] is True)

    # 18. Respond back to candidate (emails note)
    r = c.post(f"/api/verification/{req_id}/respond", headers=hh)
    check("respond to candidate 200", r.status_code == 200)

    # 19. Candidate re-applies, HR verifies
    r = c.post("/api/verification/apply", headers=ch)
    check("re-apply 200", r.status_code == 200)
    r = c.get("/api/verification/queue", headers=hh)
    req_id2 = r.json()[0]["id"]
    r = c.post(f"/api/verification/{req_id2}/note", headers=hh,
               json={"body": "All documents verified. Welcome aboard!", "decision": "verified"})
    check("HR verify 200", r.status_code == 200 and r.json()["status"] == "verified")
    r = c.get("/api/documents/progress", headers=ch)
    check("candidate final status = verified", r.json()["submission_status"] == "verified")

    # 20. Frontend is served
    r = c.get("/")
    check("index served", r.status_code == 200 and "Qarshi" in r.text)
    r = c.get("/css/styles.css")
    check("stylesheet served", r.status_code == 200)

print("\n" + ("ALL TESTS PASSED" if not failures else f"{len(failures)} FAILURE(S): {failures}"))
