/* Candidate dashboard: uploads, progress, verification status. */
(function () {
  const user = requireAuth(["candidate"]);
  if (!user) return;
  mountUserChip("#userChip", user);

  const RING_CIRCUMFERENCE = 2 * Math.PI * 62; // r=62
  let config = null;      // {categories, documents}
  let progress = null;    // /api/documents/progress
  let lastStatus = null;
  let pollTimer = null;

  const STATUS_STEPS = [
    { key: "collecting", label: "Collecting" },
    { key: "submitted", label: "Submitted" },
    { key: "under_review", label: "Under review" },
    { key: "verified", label: "Verified" },
  ];
  const STATUS_ORDER = { collecting: 0, submitted: 1, under_review: 2, changes_requested: 2, verified: 3, rejected: 3 };
  const STATUS_LABELS = {
    collecting: "Collecting documents", submitted: "Submitted for verification",
    under_review: "Under review", changes_requested: "Changes requested",
    verified: "Verified", rejected: "Rejected",
  };

  async function loadConfig() {
    config = await API.request("/api/document-config");
  }

  async function refresh() {
    progress = await API.request("/api/documents/progress");
    render();
    // Detect status transitions to surface a toast + refresh notes.
    if (lastStatus && lastStatus !== progress.submission_status) {
      toast(`Status updated: ${STATUS_LABELS[progress.submission_status]}`, "ok");
      loadNotes();
    }
    lastStatus = progress.submission_status;
  }

  /* ---------- Rendering ---------- */
  function render() {
    renderRing();
    renderStepper();
    renderTimeline();
    renderBanner();
    renderApply();
    renderUploaders();
  }

  function renderRing() {
    const pct = progress.percent;
    const offset = RING_CIRCUMFERENCE * (1 - pct / 100);
    const ring = document.getElementById("ringValue");
    ring.setAttribute("stroke-dasharray", RING_CIRCUMFERENCE.toFixed(1));
    ring.setAttribute("stroke-dashoffset", offset.toFixed(1));
    document.getElementById("ringPct").textContent = pct + "%";
    document.getElementById("ringCount").textContent =
      `${progress.required_completed} of ${progress.required_total}`;
  }

  function renderStepper() {
    const el = document.getElementById("stepper");
    el.innerHTML = progress.categories.map((c) => {
      const complete = c.complete;
      const active = !complete && c.completed_required > 0;
      const cls = complete ? "complete" : (active ? "active" : "");
      const node = complete ? "✓" : (progress.categories.indexOf(c) + 1);
      return `<li class="${cls}">
        <div class="node">${node}</div>
        <div class="step-title">${c.name}</div>
        <div class="step-meta">${c.completed_required} / ${c.total_required} required</div>
      </li>`;
    }).join("");
  }

  function renderTimeline() {
    const el = document.getElementById("timeline");
    const status = progress.submission_status;
    const rejected = status === "rejected";
    const changes = status === "changes_requested";
    const currentIdx = STATUS_ORDER[status];

    el.innerHTML = STATUS_STEPS.map((step, i) => {
      let cls = "";
      const stepIdx = STATUS_ORDER[step.key];
      if (i < currentIdx) cls = "done";
      else if (i === currentIdx) cls = "current";

      let dot = i < currentIdx ? "✓" : (i + 1);
      let label = step.label;
      // Final node reflects the actual outcome.
      if (i === 3 && rejected) { cls = "reject"; dot = "✕"; label = "Rejected"; }
      if (i === 2 && changes) { label = "Changes requested"; }
      return `<div class="tl-step ${cls}">
        <div class="tl-dot">${dot}</div>
        <div class="tl-label">${label}</div>
      </div>`;
    }).join("");
  }

  function renderBanner() {
    const el = document.getElementById("statusBanner");
    const s = progress.submission_status;
    const map = {
      collecting: ["info", "Upload all required documents, then apply for verification."],
      submitted: ["info", "Your file has been sent to HR. You’ll be notified when review begins."],
      under_review: ["warn", "HR is reviewing your file. No changes can be made right now."],
      changes_requested: ["warn", "HR requested changes. Update the flagged documents and re-apply."],
      verified: ["ok", "Your documents have been verified. Nothing further is required."],
      rejected: ["info", "Your submission was not accepted. See the HR notes below."],
    };
    const [cls, text] = map[s] || ["info", ""];
    el.className = `status-banner ${cls}`;
    el.textContent = text;
  }

  function renderApply() {
    const btn = document.getElementById("applyBtn");
    const hint = document.getElementById("applyHint");
    const s = progress.submission_status;
    const editable = (s === "collecting" || s === "changes_requested");

    if (!editable) {
      btn.disabled = true;
      btn.textContent = s === "verified" ? "Verified ✓" : "Submitted";
      hint.textContent = s === "under_review" ? "Locked while HR reviews your file." : "";
      return;
    }
    btn.disabled = !progress.can_apply;
    btn.textContent = s === "changes_requested" ? "Re-apply for verification" : "Apply for verification";
    hint.textContent = progress.can_apply ? "" :
      `Upload ${progress.required_total - progress.required_completed} more required document(s) to continue.`;
  }

  function aiFlag(doc) {
    if (!doc.ai_status || doc.ai_status === "pending") return "";
    const map = { passed: "ai-passed", warning: "ai-warning", failed: "ai-failed", skipped: "ai-skipped" };
    const label = { passed: "AI: looks good", warning: "AI: check this", failed: "AI: likely wrong", skipped: "" };
    if (!label[doc.ai_status]) return "";
    const title = doc.ai_feedback ? ` title="${doc.ai_feedback.replace(/"/g, "'")}"` : "";
    return `<span class="ai-flag ${map[doc.ai_status]}"${title}>${label[doc.ai_status]}</span>`;
  }

  function renderUploaders() {
    const area = document.getElementById("uploadArea");
    const s = progress.submission_status;
    const editable = (s === "collecting" || s === "changes_requested");
    const docsByCat = {};
    progress.documents.forEach(d => { (docsByCat[d.category] ||= []).push(d); });

    area.innerHTML = config.categories.map((cat, ci) => {
      const docs = docsByCat[cat] || [];
      const reqDone = docs.filter(d => d.required && d.uploaded).length;
      const reqTotal = docs.filter(d => d.required).length;
      const tiles = docs.map(d => renderTile(d, editable)).join("");
      return `<div class="cat-block">
        <div class="cat-head">
          <span class="idx">${ci + 1}</span>
          <h3>${cat}</h3>
          <span class="count">${reqDone}/${reqTotal} required</span>
        </div>
        ${tiles}
      </div>`;
    }).join("");

    // Wire up file inputs and remove buttons.
    $$(".file-input", area).forEach(inp => {
      inp.addEventListener("change", (e) => handleUpload(e.target.dataset.key, e.target.files, e.target));
    });
    $$(".file-pill .rm", area).forEach(btn => {
      btn.addEventListener("click", () => handleDelete(btn.dataset.id));
    });
    $$(".doc-view-btn", area).forEach(btn => {
      btn.addEventListener("click", () => openDocViewer(btn.dataset.url, btn.dataset.name, btn.dataset.type));
    });
  }

  function renderTile(d, editable) {
    const badges = [
      d.required ? `<span class="badge badge-req">Required</span>` : `<span class="badge badge-opt">Optional</span>`,
      d.attested ? `<span class="badge badge-attest">Attested</span>` : "",
    ].join("");

    const pills = d.files.map(f => `
      <span class="file-pill">
        <span class="name" title="${f.original_filename}">${f.original_filename}</span>
        ${aiFlag(f)}
        <button class="rm-view doc-view-btn" title="View"
          data-url="/api/documents/file/${f.id}?token=${API.token()}"
          data-name="${(f.original_filename || "Document").replace(/"/g, "&quot;")}"
          data-type="${f.content_type || ""}"
          style="width:22px;height:22px;border-radius:50%;display:grid;place-items:center;border:none;background:transparent;cursor:pointer;">↗</button>
        ${editable ? `<button class="rm" data-id="${f.id}" title="Remove">✕</button>` : ""}
      </span>`).join("");

    const canAddMore = editable && (d.allow_multiple || !d.uploaded);
    const uploader = canAddMore ? `
      <label class="btn btn-ghost btn-sm" style="cursor:pointer;">
        ${d.uploaded && d.allow_multiple ? "Add another" : "Upload"}
        <input type="file" class="file-input" data-key="${d.key}"
               accept=".pdf,.png,.jpg,.jpeg,.webp" ${d.allow_multiple ? "multiple" : ""}>
      </label>` : "";

    return `<div class="doc-tile ${d.uploaded ? "done" : ""}">
      <div class="doc-check">✓</div>
      <div class="doc-main">
        <div class="doc-title">${d.label} ${badges}</div>
        <div class="doc-hint">${d.hint}</div>
        <div>${pills}</div>
      </div>
      <div class="doc-actions">${uploader}</div>
    </div>`;
  }

  /* ---------- Actions ---------- */
  async function handleUpload(key, files, inputEl) {
    if (!files || !files.length) return;
    for (const file of files) {
      const fd = new FormData();
      fd.append("file", file);
      try {
        toast(`Uploading ${file.name}…`);
        await API.request(`/api/documents/upload/${key}`, { method: "POST", body: fd, isForm: true });
      } catch (e) { toast(e.message, "err"); }
    }
    inputEl.value = "";
    await refresh();
    toast("Upload saved.", "ok");
  }

  async function handleDelete(id) {
    try {
      await API.request(`/api/documents/${id}`, { method: "DELETE" });
      await refresh();
      toast("Removed.", "ok");
    } catch (e) { toast(e.message, "err"); }
  }

  async function apply() {
    const btn = document.getElementById("applyBtn");
    btn.disabled = true;
    const original = btn.textContent;
    btn.innerHTML = `<span class="spinner"></span> Submitting`;
    try {
      const res = await API.request("/api/verification/apply", { method: "POST" });
      toast(res.message, "ok");
      await refresh();
      await loadNotes();
    } catch (e) {
      toast(e.message, "err");
      btn.disabled = false; btn.textContent = original;
    }
  }
  document.getElementById("applyBtn").addEventListener("click", apply);

  /* ---------- HR notes (verification responses) ---------- */
  async function loadNotes() {
    try {
      const reqs = await API.request("/api/verification/mine");
      const area = document.getElementById("notesArea");
      if (!reqs.length) { area.innerHTML = ""; return; }
      const latest = reqs[0];
      if (!latest.notes.length) {
        area.innerHTML = `<p class="muted" style="font-size:13px;margin-top:14px;">No notes from HR yet.</p>`;
        return;
      }
      area.innerHTML = `<div style="font-weight:700;font-size:13px;margin:16px 0 10px;">Notes from HR</div>` +
        latest.notes.map(n => `
          <div class="note">
            <div class="n-head"><span>${n.author_name || "HR"}</span>
              <span>${new Date(n.created_at).toLocaleString()}</span></div>
            <div class="n-body">${n.body.replace(/</g, "&lt;")}</div>
          </div>`).join("");
    } catch { /* ignore */ }
  }

  /* ---------- Boot + polling ---------- */
  (async function boot() {
    try {
      await loadConfig();
      await refresh();
      await loadNotes();
      // Poll for HR-driven status changes every 20s ("real-time" updates).
      pollTimer = setInterval(refresh, 20000);
    } catch (e) {
      toast(e.message, "err");
    }
  })();

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { clearInterval(pollTimer); }
    else { refresh(); loadNotes(); pollTimer = setInterval(refresh, 20000); }
  });
})();
