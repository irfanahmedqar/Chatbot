/* Authentication page logic. */
(async function () {
  // If already signed in, skip straight to the right portal.
  const existing = API.user();
  if (API.token() && existing) {
    location.href = (existing.role === "hr" || existing.role === "admin")
      ? "/verify.html" : "/dashboard.html";
    return;
  }

  // Tabs
  const tabSignin = $("#tabSignin"), tabSignup = $("#tabSignup");
  const signinView = $("#signinView"), signupView = $("#signupView");
  function show(which) {
    const signin = which === "signin";
    tabSignin.classList.toggle("active", signin);
    tabSignup.classList.toggle("active", !signin);
    signinView.classList.toggle("hidden", !signin);
    signupView.classList.toggle("hidden", signin);
  }
  tabSignin.addEventListener("click", () => show("signin"));
  tabSignup.addEventListener("click", () => show("signup"));

  function redirectByRole(role) {
    location.href = (role === "hr" || role === "admin") ? "/verify.html" : "/dashboard.html";
  }

  async function withBusy(btn, fn) {
    const original = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner"></span> Please wait`;
    try { await fn(); }
    catch (e) { toast(e.message, "err"); }
    finally { btn.disabled = false; btn.innerHTML = original; }
  }

  // Sign in
  $("#signinBtn").addEventListener("click", (ev) => withBusy(ev.currentTarget, async () => {
    const email = $("#siEmail").value.trim(), password = $("#siPass").value;
    if (!email || !password) throw new Error("Enter your email and password.");
    const data = await API.request("/api/auth/login", { method: "POST", body: { email, password } });
    API.setSession(data);
    redirectByRole(data.role);
  }));

  // Sign up
  $("#signupBtn").addEventListener("click", (ev) => withBusy(ev.currentTarget, async () => {
    const full_name = $("#suName").value.trim();
    const email = $("#suEmail").value.trim();
    const password = $("#suPass").value;
    if (!full_name || !email || !password) throw new Error("Please fill in all fields.");
    if (password.length < 8) throw new Error("Password must be at least 8 characters.");
    const res = await API.request("/api/auth/signup", { method: "POST", body: { full_name, email, password } });
    if (res.access_token) {
      // Simple signup — we're logged in already.
      API.setSession(res);
      redirectByRole(res.role);
      return;
    }
    toast(res.message, "ok");
    show("signin");
    $("#siEmail").value = email;
  }));

  // Resend verification
  $("#resendLink").addEventListener("click", async (e) => {
    e.preventDefault();
    const email = $("#siEmail").value.trim(), password = $("#siPass").value;
    if (!email || !password) { toast("Enter your email and password first, then resend.", "err"); return; }
    try {
      const res = await API.request("/api/auth/resend-verification", { method: "POST", body: { email, password } });
      toast(res.message, "ok");
    } catch (e) { toast(e.message, "err"); }
  });

  // Google Sign-In (only if configured)
  try {
    const cfg = await API.request("/api/auth/config");
    // Hide the "resend confirmation" link when verification isn't required.
    if (!cfg.require_email_verification) {
      const resend = $("#resendLink");
      if (resend && resend.parentElement) resend.parentElement.classList.add("hidden");
    }
    if (cfg.google_client_id) {
      window.handleGoogleCredential = async (response) => {
        try {
          const data = await API.request("/api/auth/google", {
            method: "POST", body: { credential: response.credential },
          });
          API.setSession(data);
          redirectByRole(data.role);
        } catch (e) { toast(e.message, "err"); }
      };
      const s = document.createElement("script");
      s.src = "https://accounts.google.com/gsi/client";
      s.async = true; s.defer = true;
      s.onload = () => {
        google.accounts.id.initialize({
          client_id: cfg.google_client_id,
          callback: window.handleGoogleCredential,
        });
        google.accounts.id.renderButton($("#googleBtnHolder"), {
          theme: "outline", size: "large", width: 340, text: "continue_with",
        });
      };
      document.head.appendChild(s);
    } else {
      $("#googleDivider").classList.add("hidden");
      const hint = $("#googleHint");
      hint.classList.remove("hidden");
      hint.textContent = "Google Sign-In appears here once GOOGLE_CLIENT_ID is configured.";
    }
  } catch { /* config endpoint optional */ }
})();
