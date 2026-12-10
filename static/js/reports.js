(() => {
  const $ = (id) => document.getElementById(id);
  const MAX = 5 * 1024 * 1024;

  async function load() {
    try {
      const { reports } = await App.api("/api/student/reports/");
      $("reports-body").innerHTML = reports.length ? reports.map((r) => `
        <tr><td>${r.week}</td><td>${App.esc(r.title)}</td>
          <td><a href="${App.esc(r.url)}">${App.esc(r.file)}</a> <span class="text-muted small">(${r.size_kb} KB)</span></td>
          <td>${App.statusBadge(r.status)}</td>
          <td>${r.grade ?? "—"}</td><td class="task-cell">${App.esc(r.feedback)}</td></tr>`).join("")
        : `<tr><td colspan="6" class="text-center text-muted">No reports uploaded yet.</td></tr>`;
    } catch (e) { App.toast(e.message, "danger"); }
  }

  $("upload-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target, file = form.elements.file.files[0];
    form.classList.add("was-validated");
    form.elements.file.setCustomValidity("");
    if (file && (!file.name.toLowerCase().endsWith(".pdf") || file.size > MAX))
      form.elements.file.setCustomValidity("PDF only, max 5 MB.");
    if (!form.checkValidity()) return;
    const btn = form.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      await App.api("/api/student/reports/", { method: "POST", form: new FormData(form) });
      App.toast("Report uploaded."); form.reset(); form.classList.remove("was-validated"); load();
    } catch (e) { App.showFieldErrors(form, e.fields); App.toast(e.message, "danger"); }
    finally { btn.disabled = false; }
  });

  load();
})();
