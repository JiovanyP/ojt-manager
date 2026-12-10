/* Shared helpers: CSRF-protected fetch wrapper, HTML escaping, toasts. */
const App = (() => {
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const MAP = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => MAP[c]);

  async function api(url, { method = "GET", json, form } = {}) {
    const opts = { method, credentials: "same-origin", headers: { "X-CSRFToken": csrf, Accept: "application/json" } };
    if (json !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(json); }
    if (form) opts.body = form;
    const res = await fetch(url, opts);
    if (res.status === 401) { window.location = "/login/"; throw new Error("Session expired"); }
    let data = {};
    try { data = await res.json(); } catch (_) { /* non-JSON error page */ }
    if (!res.ok || data.ok === false) {
      const err = new Error(data.error || `Request failed (${res.status})`);
      err.fields = data.fields || {};
      throw err;
    }
    return data;
  }

  function toast(message, type = "success") {
    const box = document.getElementById("toasts");
    const el = document.createElement("div");
    el.className = `toast align-items-center text-bg-${type} border-0`;
    el.setAttribute("role", "alert");
    const wrap = document.createElement("div");
    wrap.className = "d-flex";
    const body = document.createElement("div");
    body.className = "toast-body";
    body.textContent = message;               // textContent => XSS-safe
    const close = document.createElement("button");
    close.type = "button"; close.className = "btn-close btn-close-white me-2 m-auto";
    close.setAttribute("data-bs-dismiss", "toast"); close.setAttribute("aria-label", "Close");
    wrap.append(body, close); el.append(wrap); box.append(el);
    const t = new bootstrap.Toast(el, { delay: 4000 });
    el.addEventListener("hidden.bs.toast", () => el.remove());
    t.show();
  }

  const RISK = {
    on_track: ["success", "On track"], behind: ["warning", "Behind"],
    at_risk: ["danger", "At risk"], completed: ["primary", "Completed"],
  };
  const riskBadge = (r) => `<span class="badge text-bg-${RISK[r][0]}">${RISK[r][1]}</span>`;
  const STATUS = { pending: "secondary", approved: "success", rejected: "danger", graded: "success" };
  const statusBadge = (s) => `<span class="badge text-bg-${STATUS[s] || "secondary"} text-capitalize">${esc(s)}</span>`;
  const progressBar = (pct) =>
    `<div class="progress" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">
       <div class="progress-bar" style="width:${pct}%">${pct}%</div></div>`;

  /* Show server-side field errors under Bootstrap inputs (dual-layer validation). */
  function showFieldErrors(form, fields) {
    form.querySelectorAll(".is-invalid").forEach((e) => e.classList.remove("is-invalid"));
    Object.entries(fields || {}).forEach(([name, msgs]) => {
      const input = form.elements[name];
      if (!input) return;
      input.classList.add("is-invalid");
      const fb = input.parentElement.querySelector(".invalid-feedback");
      if (fb) fb.textContent = msgs.join(" ");
    });
  }

  return { api, esc, toast, riskBadge, statusBadge, progressBar, showFieldErrors };
})();
