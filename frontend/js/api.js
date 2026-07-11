/* Shared helpers used by every page. */
const API = {
  token() { return localStorage.getItem("qarshi_token"); },
  setSession(data) {
    localStorage.setItem("qarshi_token", data.access_token);
    localStorage.setItem("qarshi_user", JSON.stringify({
      role: data.role, full_name: data.full_name, email: data.email,
    }));
  },
  user() {
    try { return JSON.parse(localStorage.getItem("qarshi_user") || "null"); }
    catch { return null; }
  },
  clear() { localStorage.removeItem("qarshi_token"); localStorage.removeItem("qarshi_user"); },

  async request(path, { method = "GET", body, isForm = false } = {}) {
    const headers = {};
    const token = this.token();
    if (token) headers["Authorization"] = `Bearer ${token}`;
    if (!isForm && body !== undefined) headers["Content-Type"] = "application/json";

    const res = await fetch(path, {
      method,
      headers,
      body: isForm ? body : (body !== undefined ? JSON.stringify(body) : undefined),
    });

    if (res.status === 401) {
      // Session expired — bounce to login unless we're already there.
      if (!location.pathname.endsWith("/") && !location.pathname.endsWith("index.html")) {
        this.clear();
        location.href = "/";
      }
    }

    let data = null;
    const text = await res.text();
    if (text) { try { data = JSON.parse(text); } catch { data = text; } }

    if (!res.ok) {
      const msg = (data && data.detail) ? data.detail
        : (typeof data === "string" ? data : "Something went wrong.");
      throw new Error(msg);
    }
    return data;
  },
};

/* Toasts */
function toast(message, type = "") {
  let holder = document.getElementById("toast-holder");
  if (!holder) {
    holder = document.createElement("div");
    holder.id = "toast-holder";
    document.body.appendChild(holder);
  }
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  holder.appendChild(el);
  setTimeout(() => {
    el.style.transition = "opacity .3s, transform .3s";
    el.style.opacity = "0";
    el.style.transform = "translateY(8px)";
    setTimeout(() => el.remove(), 300);
  }, 3800);
}

/* Tiny DOM helper */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function initials(name) {
  if (!name) return "?";
  return name.trim().split(/\s+/).slice(0, 2).map(w => w[0].toUpperCase()).join("");
}

function requireAuth(roles = null) {
  const user = API.user();
  if (!API.token() || !user) { location.href = "/"; return null; }
  if (roles && !roles.includes(user.role)) {
    // Wrong portal for this role — route to the correct one.
    location.href = (user.role === "hr" || user.role === "admin") ? "/verify.html" : "/dashboard.html";
    return null;
  }
  return user;
}

function mountUserChip(selector, user) {
  const el = $(selector);
  if (!el) return;
  el.innerHTML = `
    <div class="user-chip">
      <span>${user.full_name || user.email}</span>
      <div class="avatar">${initials(user.full_name || user.email)}</div>
    </div>
    <button class="btn btn-ghost btn-sm" id="logoutBtn">Sign out</button>`;
  $("#logoutBtn").addEventListener("click", () => { API.clear(); location.href = "/"; });
}

/* ==========================================================================
   In-app document viewer (lightbox) — shared by the candidate and HR portals.
   Opens images and PDFs inline with zoom/pan, instead of forcing a download.
   Works with mouse, trackpad, and touch (pinch-to-zoom + drag to pan).
   ========================================================================== */
function openDocViewer(url, name = "Document", contentType = "") {
  const isPdf = /pdf/i.test(contentType) || /\.pdf(\?|$)/i.test(url);

  // Build overlay
  const overlay = document.createElement("div");
  overlay.className = "viewer-overlay";
  overlay.innerHTML = `
    <div class="viewer-shell" role="dialog" aria-modal="true" aria-label="Document viewer">
      <div class="viewer-bar">
        <div class="viewer-name" title="${name}">${name}</div>
        <div class="viewer-tools">
          ${isPdf ? "" : `
            <button class="viewer-btn" data-act="out" aria-label="Zoom out">−</button>
            <span class="viewer-zoom" data-role="zoom">100%</span>
            <button class="viewer-btn" data-act="in" aria-label="Zoom in">+</button>
            <button class="viewer-btn" data-act="reset" aria-label="Reset zoom">Reset</button>`}
          <a class="viewer-btn" data-act="new" href="${url}" target="_blank" rel="noopener" aria-label="Open in new tab">↗ Tab</a>
          <a class="viewer-btn" data-act="dl" href="${url}${url.includes("?") ? "&" : "?"}download=1" aria-label="Download">↓ Save</a>
          <button class="viewer-btn viewer-close" data-act="close" aria-label="Close">✕</button>
        </div>
      </div>
      <div class="viewer-body" data-role="body">
        ${isPdf
          ? `<iframe class="viewer-frame" src="${url}" title="${name}"></iframe>`
          : `<img class="viewer-img" src="${url}" alt="${name}" draggable="false">`}
      </div>
      ${isPdf ? `<div class="viewer-hint">If the PDF doesn’t appear on your phone, tap “↗ Tab”.</div>` : ""}
    </div>`;
  document.body.appendChild(overlay);
  document.body.style.overflow = "hidden";

  const close = () => {
    document.body.style.overflow = "";
    overlay.remove();
    document.removeEventListener("keydown", onKey);
  };
  const onKey = (e) => { if (e.key === "Escape") close(); };
  document.addEventListener("keydown", onKey);
  overlay.addEventListener("mousedown", (e) => { if (e.target === overlay) close(); });
  overlay.querySelector('[data-act="close"]').addEventListener("click", close);

  if (isPdf) return; // browser's native PDF viewer handles zoom/scroll

  /* ---- Image zoom & pan ---- */
  const body = overlay.querySelector('[data-role="body"]');
  const img = overlay.querySelector(".viewer-img");
  const zoomLabel = overlay.querySelector('[data-role="zoom"]');
  let scale = 1, tx = 0, ty = 0;
  const MIN = 1, MAX = 6;

  const apply = () => {
    img.style.transform = `translate(${tx}px, ${ty}px) scale(${scale})`;
    zoomLabel.textContent = Math.round(scale * 100) + "%";
    body.classList.toggle("zoomed", scale > 1);
  };
  const setScale = (next, cx, cy) => {
    next = Math.max(MIN, Math.min(MAX, next));
    if (next === scale) return;
    // Zoom toward a focal point (cursor / pinch centre) if provided
    if (cx != null) {
      const rect = img.getBoundingClientRect();
      const ox = cx - (rect.left + rect.width / 2);
      const oy = cy - (rect.top + rect.height / 2);
      tx -= ox * (next / scale - 1);
      ty -= oy * (next / scale - 1);
    }
    scale = next;
    if (scale === 1) { tx = 0; ty = 0; }
    apply();
  };

  overlay.querySelector('[data-act="in"]').addEventListener("click", () => setScale(scale + 0.5));
  overlay.querySelector('[data-act="out"]').addEventListener("click", () => setScale(scale - 0.5));
  overlay.querySelector('[data-act="reset"]').addEventListener("click", () => { scale = 1; tx = 0; ty = 0; apply(); });

  // Wheel / trackpad zoom
  body.addEventListener("wheel", (e) => {
    e.preventDefault();
    setScale(scale + (e.deltaY < 0 ? 0.3 : -0.3), e.clientX, e.clientY);
  }, { passive: false });

  // Double-click / double-tap toggles zoom
  img.addEventListener("dblclick", (e) => {
    if (scale > 1) { scale = 1; tx = 0; ty = 0; apply(); }
    else setScale(2.5, e.clientX, e.clientY);
  });

  // Pointer-based drag (pan) + pinch (touch)
  const pointers = new Map();
  let startTx = 0, startTy = 0, startX = 0, startY = 0, pinchDist = 0, pinchScale = 1;

  body.addEventListener("pointerdown", (e) => {
    body.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 1) {
      startX = e.clientX; startY = e.clientY; startTx = tx; startTy = ty;
    } else if (pointers.size === 2) {
      const pts = [...pointers.values()];
      pinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y) || 1;
      pinchScale = scale;
    }
  });
  body.addEventListener("pointermove", (e) => {
    if (!pointers.has(e.pointerId)) return;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const pts = [...pointers.values()];
    if (pointers.size === 2) {
      const dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y) || 1;
      const cx = (pts[0].x + pts[1].x) / 2, cy = (pts[0].y + pts[1].y) / 2;
      setScale(pinchScale * (dist / pinchDist), cx, cy);
    } else if (pointers.size === 1 && scale > 1) {
      tx = startTx + (e.clientX - startX);
      ty = startTy + (e.clientY - startY);
      apply();
    }
  });
  const endPointer = (e) => {
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinchDist = 0;
  };
  body.addEventListener("pointerup", endPointer);
  body.addEventListener("pointercancel", endPointer);

  img.addEventListener("load", apply);
  apply();
}
