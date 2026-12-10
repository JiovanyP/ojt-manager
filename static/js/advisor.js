(() => {
  const $ = (id) => document.getElementById(id);
  const logs = new Map(), reports = new Map();
  let chart, reviewId = null, gradeId = null, timer;

  async function loadStudents() {
    const qs = new URLSearchParams({ q: $("search").value, risk: $("risk-filter").value });
    try {
      const { students } = await App.api(`/api/advisor/students/?${qs}`);   // AJAX filter, no reload
      $("students-body").innerHTML = students.length ? students.map((s) => `
        <tr><td>${App.esc(s.name)}</td><td>${App.esc(s.company)}</td>
          <td>${s.approved} / ${s.required} h <span class="text-muted small">(+${s.pending} pending)</span></td>
          <td style="min-width:120px">${App.progressBar(s.percent)}</td><td>${App.riskBadge(s.risk)}</td></tr>`).join("")
        : `<tr><td colspan="5" class="text-center text-muted">No students match.</td></tr>`;
      const data = { labels: students.map((s) => s.name), datasets: [
        { label: "Approved (h)", data: students.map((s) => s.approved), backgroundColor: "#198754" },
        { label: "Required (h)", data: students.map((s) => s.required), backgroundColor: "#ced4da" }] };
      if (chart) { chart.data = data; chart.update(); }
      else chart = new Chart($("chart"), { type: "bar", data, options: { responsive: true, maintainAspectRatio: false,
        scales: { y: { beginAtZero: true, title: { display: true, text: "Hours" } } } } });
    } catch (e) { App.toast(e.message, "danger"); }
  }

  async function loadLogs() {
    try {
      const { logs: rows } = await App.api("/api/advisor/logs/");
      logs.clear(); rows.forEach((l) => logs.set(l.id, l));
      $("pending-count").textContent = rows.length;
      $("logs-body").innerHTML = rows.length ? rows.map((l) => `
        <tr><td>${App.esc(l.student)}</td><td>${App.esc(l.date)}</td><td>${l.hours}</td>
          <td class="task-cell">${App.esc(l.tasks)}</td>
          <td><button class="btn btn-sm btn-brand" data-review="${l.id}">Review</button></td></tr>`).join("")
        : `<tr><td colspan="5" class="text-center text-muted">Nothing waiting for review 🎉</td></tr>`;
    } catch (e) { App.toast(e.message, "danger"); }
  }

  async function loadReports() {
    try {
      const { reports: rows } = await App.api("/api/advisor/reports/");
      reports.clear(); rows.forEach((r) => reports.set(r.id, r));
      $("reports-body").innerHTML = rows.length ? rows.map((r) => `
        <tr><td>${App.esc(r.student)}</td><td>Wk ${r.week}: ${App.esc(r.title)}</td>
          <td><a href="${App.esc(r.url)}">Download PDF</a></td><td>${App.statusBadge(r.status)}</td>
          <td>${r.grade ?? "—"}</td>
          <td><button class="btn btn-sm btn-outline-primary" data-grade="${r.id}">${r.status === "graded" ? "Re-grade" : "Grade"}</button></td></tr>`).join("")
        : `<tr><td colspan="6" class="text-center text-muted">No submissions yet.</td></tr>`;
    } catch (e) { App.toast(e.message, "danger"); }
  }

  /* ---- filters ---- */
  $("search").addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(loadStudents, 250); });
  $("risk-filter").addEventListener("change", loadStudents);

  /* ---- review modal (approve / reject) ---- */
  $("logs-body").addEventListener("click", (ev) => {
    const id = ev.target.dataset.review; if (!id) return;
    reviewId = +id; const l = logs.get(reviewId);
    $("review-info").textContent = `${l.student} · ${l.date} · ${l.clock_in}–${l.clock_out} (${l.hours} h)`;
    $("review-tasks").textContent = l.tasks;
    $("review-comment").value = "";
    $("review-comment").classList.remove("is-invalid");
    bootstrap.Modal.getOrCreateInstance($("review-modal")).show();
  });
  document.querySelectorAll("[data-decision]").forEach((btn) => btn.addEventListener("click", async () => {
    const action = btn.dataset.decision, comment = $("review-comment").value.trim();
    if (action === "reject" && !comment) { $("review-comment").classList.add("is-invalid"); return; }
    try {
      await App.api(`/api/advisor/logs/${reviewId}/review/`, { method: "POST", json: { action, comment } });
      bootstrap.Modal.getInstance($("review-modal")).hide();
      App.toast(action === "approve" ? "Log approved." : "Log rejected.");
      loadLogs(); loadStudents();
    } catch (e) { App.toast(e.message, "danger"); }
  }));

  /* ---- grade modal ---- */
  $("reports-body").addEventListener("click", (ev) => {
    const id = ev.target.dataset.grade; if (!id) return;
    gradeId = +id; const r = reports.get(gradeId);
    $("grade-info").textContent = `${r.student} · Week ${r.week}: ${r.title}`;
    $("grade").value = r.grade ?? ""; $("feedback").value = r.feedback || "";
    $("grade-form").classList.remove("was-validated");
    bootstrap.Modal.getOrCreateInstance($("grade-modal")).show();
  });
  $("grade-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target; form.classList.add("was-validated");
    if (!form.checkValidity()) return;
    try {
      await App.api(`/api/advisor/reports/${gradeId}/grade/`, { method: "POST",
        json: { grade: $("grade").value, feedback: $("feedback").value } });
      bootstrap.Modal.getInstance($("grade-modal")).hide();
      App.toast("Grade saved."); loadReports();
    } catch (e) { App.showFieldErrors(form, e.fields); App.toast(e.message, "danger"); }
  });

  loadStudents(); loadLogs(); loadReports();
})();
