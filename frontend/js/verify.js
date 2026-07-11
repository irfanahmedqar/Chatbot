/* HR verification portal. */
(function () {
  const user = requireAuth(["hr", "admin"]);
  if (!user) return;
  mountUserChip("#userChip", user);

  let activeId = null;

  const STATUS_LABELS = {
    collecting: "Collecting", submitted: "Submitted", under_review: "Under review",
    changes_requested: "Changes requested", verified: "Verified", rejected: "Rejected",
  };

  function pill(status) {
    return `<span class="pill pill-${status}">${STATUS_LABELS[status] || status}</span>`;
  }

  async function loadQueue() {
    const el = document.getElementById("queue");
    try {
      const items = await API.request("/api/verification/queue");
      if (!items.length) { el.innerHTML = `<div class="empty">No submissions yet.</div>`; return; }
      el.innerHTML = items.map(it => `
        <div class="queue-item ${it.id === activeId ? "active" : ""}" data-id="${it.id}">
          <div class="qi-name">${it.candidate_name || "Candidate"}</div>
          <div class="qi-email">${it.candidate_email}</div>
          ${pill(it.status)}
        </div>`).join("");
      $$(".queue-item", el).forEach(node =>
        node.addEventListener("click", () => openRequest(Number(node.dataset.id))));
    } catch (e) { el.innerHTML = `<div class="empty">${e.message}</div>`; }
  }

  async function openRequest(id) {
    activeId = id;
    $$(".queue-item").forEach(n => n.classList.toggle("active", Number(n.dataset.id) === id));
    const detail = document.getElementById("detail");
    detail.innerHTML = `<div class="card card-pad"><div class="empty"><span class="spinner dark"></span> Loading file…</div></div>`;
    try {
      const [req, docs] = await Promise.all([
        API.request(`/api/verification/${id}`),
        API.request(`/api/verification/${id}/documents`),
      ]);
      renderDetail(req, docs);
      loadQueue(); // refresh status pill (opening marks under_review)
    } catch (e) {
      detail.innerHTML = `<div class="card card-pad"><div class="empty">${e.message}</div></div>`;
    }
  }

  function aiChip(d) {
    if (!d.ai_status || d.ai_status === "pending" || d.ai_status === "skipped") return "";
    const map = { passed: "ai-passed", warning: "ai-warning", failed: "ai-failed" };
    const label = { passed: "AI ✓", warning: "AI ?", failed: "AI ✕" };
    if (!map[d.ai_status]) return "";
    const title = d.ai_feedback ? ` title="${d.ai_feedback.replace(/"/g, "'")}"` : "";
    return `<span class="ai-flag ${map[d.ai_status]}"${title}>${label[d.ai_status]}</span>`;
  }

  function fmtSize(n) {
    if (n > 1024 * 1024) return (n / 1024 / 1024).toFixed(1) + " MB";
    if (n > 1024) return Math.round(n / 1024) + " KB";
    return n + " B";
  }

  function renderDetail(req, docs) {
    const detail = document.getElementById("detail");
    const resolved = (req.status === "verified" || req.status === "rejected");

    const docRows = docs.length ? docs.map(d => `
      <div class="doc-review">
        <div style="flex:1;">
          <div class="dr-name">${d.filename} ${aiChip(d)}</div>
          <div class="dr-meta">${d.doc_type} · ${d.content_type || "file"} · ${fmtSize(d.size_bytes)}
            ${d.ai_feedback && d.ai_status !== "skipped" ? `· <span class="muted">${d.ai_feedback}</span>` : ""}</div>
        </div>
        <button class="btn btn-ghost btn-sm doc-view-btn"
                data-url="${d.url}?token=${API.token()}"
                data-name="${(d.filename || "Document").replace(/"/g, "&quot;")}"
                data-type="${d.content_type || ""}">View</button>
      </div>`).join("") : `<div class="empty">No documents found.</div>`;

    const notes = req.notes.length ? req.notes.map(n => `
      <div class="note">
        <div class="n-head">
          <span>${n.author_name || "HR"} ${n.decision ? "· " + pill(n.decision) : ""}</span>
          <span>${new Date(n.created_at).toLocaleString()}</span>
        </div>
        <div class="n-body">${n.body.replace(/</g, "&lt;")}</div>
      </div>`).join("") : `<p class="muted" style="font-size:13px;">No notes yet.</p>`;

    detail.innerHTML = `
      <div class="card card-pad" style="margin-bottom:24px;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap;">
          <div>
            <h2 class="section-title" style="margin-bottom:2px;">${req.candidate_name || "Candidate"}</h2>
            <div class="muted" style="font-size:14px;">${req.candidate_email}</div>
            <div style="margin-top:8px;">${pill(req.status)}
              <span class="muted" style="font-size:12px;margin-left:8px;">
                Submitted ${new Date(req.created_at).toLocaleString()}</span></div>
          </div>
          ${req.has_pdf ? `<button class="btn btn-primary" id="openPdfBtn"
              data-url="/api/verification/${req.id}/pdf?token=${API.token()}">Open compiled PDF</button>` : ""}
        </div>
      </div>

      <div class="card card-pad" style="margin-bottom:24px;">
        <h3 class="section-title" style="font-size:17px;">Submitted documents</h3>
        <p class="section-sub">Open each file to verify manually. AI flags are advisory only.</p>
        ${docRows}
      </div>

      <div class="card card-pad">
        <h3 class="section-title" style="font-size:17px;">Notes &amp; decision</h3>
        <p class="section-sub">Leave notes for missing or incorrect documents, set a decision, then respond to the candidate.</p>
        <div id="notesList">${notes}</div>

        ${resolved ? `<div class="status-banner ok" style="margin-top:16px;">This request is resolved (${STATUS_LABELS[req.status]}). You can still add notes and respond.</div>` : ""}

        <div style="margin-top:18px;">
          <textarea class="note-input" id="noteBody" placeholder="e.g. CNIC copy is not attested — please re-upload an attested copy."></textarea>
          <div class="decision-row chip-select">
            <label><input type="radio" name="decision" value="" checked><span>Note only</span></label>
            <label><input type="radio" name="decision" value="changes_requested"><span>Request changes</span></label>
            <label><input type="radio" name="decision" value="verified"><span>Verify ✓</span></label>
            <label><input type="radio" name="decision" value="rejected"><span>Reject</span></label>
          </div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;">
            <button class="btn btn-ghost" id="addNoteBtn">Save note</button>
            <button class="btn btn-primary" id="respondBtn">Respond back to candidate</button>
          </div>
          <p class="muted" style="font-size:12px;margin-top:10px;">
            “Respond back to candidate” emails the latest note and updates their status tracker.</p>
        </div>
      </div>`;

    $("#addNoteBtn").addEventListener("click", () => addNote(req.id, false));
    $("#respondBtn").addEventListener("click", () => addNote(req.id, true));

    // Open documents in the in-app viewer instead of downloading.
    $$(".doc-view-btn").forEach(btn => btn.addEventListener("click", () =>
      openDocViewer(btn.dataset.url, btn.dataset.name, btn.dataset.type)));
    const pdfBtn = $("#openPdfBtn");
    if (pdfBtn) pdfBtn.addEventListener("click", () =>
      openDocViewer(pdfBtn.dataset.url, `${req.candidate_name || "Candidate"} — compiled documents`, "application/pdf"));
  }

  async function addNote(id, thenRespond) {
    const body = $("#noteBody").value.trim();
    const decision = ($$('input[name="decision"]').find(r => r.checked) || {}).value || null;

    if (!body && thenRespond) {
      // Responding requires an existing note; if none typed, still allow if notes exist.
    } else if (!body) {
      toast("Write a note first.", "err"); return;
    }

    try {
      if (body) {
        await API.request(`/api/verification/${id}/note`, {
          method: "POST", body: { body, decision: decision || null },
        });
        $("#noteBody").value = "";
        toast("Note saved.", "ok");
      }
      if (thenRespond) {
        const res = await API.request(`/api/verification/${id}/respond`, { method: "POST" });
        toast(res.message, "ok");
      }
      await openRequest(id);
    } catch (e) { toast(e.message, "err"); }
  }

  loadQueue();
  setInterval(loadQueue, 25000); // keep the queue reasonably fresh
})();
