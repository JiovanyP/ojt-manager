(() => {
  const $ = (id) => document.getElementById(id);
  const logs = new Map();
  let chart;

  function render(d) {
    $("company").textContent = d.company;
    $("advisor").textContent = d.advisor;
    $("approved").textContent = d.approved;
    $("pending").textContent = d.pending;
    $("required").textContent = d.required;
    $("risk").innerHTML = App.riskBadge(d.risk);
    $("progress").innerHTML = App.progressBar(d.percent);

    const t = d.today, inBtn = $("btn-in"), outBtn = $("btn-out");
    if (!t) { $("clock-status").textContent = "You have not clocked in today."; inBtn.disabled = false; outBtn.disabled = true; }
    else if (!t.clock_out) { $("clock-status").textContent = `Clocked in at ${t.clock_in}. Don't forget to clock out.`; inBtn.disabled = true; outBtn.disabled = false; }
    else { $("clock-status").textContent = `Today's log is complete (${t.hours} h).`; inBtn.disabled = true; outBtn.disabled = true; }

    logs.clear();
    d.logs.forEach((l) => logs.set(l.id, l));
    $("logs-body").innerHTML = d.logs.length ? d.logs.map((l) => `
      <tr><td>${App.esc(l.date)}</td><td>${App.esc(l.clock_in)}–${App.esc(l.clock_out ?? "…")}</td>
        <td>${l.hours}</td><td class="task-cell">${App.esc(l.tasks)}</td>
        <td>${App.statusBadge(l.status)}${l.comment ? `<div class="small text-muted">${App.esc(l.comment)}</div>` : ""}</td>
        <td>${l.status === "rejected" ? `<button class="btn btn-sm btn-outline-primary" data-edit="${l.id}">Edit</button>` : ""}</td></tr>`).join("")
      : `<tr><td colspan="6" class="text-center text-muted">No logs yet. Clock in to start.</td></tr>`;

    const data = { labels: d.chart.labels, datasets: [
      { label: "Approved (h)", data: d.chart.approved, backgroundColor: "#198754" },
      { label: "Pending (h)", data: d.chart.pending, backgroundColor: "#adb5bd" }] };
    if (chart) { chart.data = data; chart.update(); return; }
    chart = new Chart($("chart"), { type: "bar", data, options: {
      responsive: true, maintainAspectRatio: false,
      scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true, title: { display: true, text: "Hours" } } } } });
  }

  async function load() {
    try { render(await App.api("/api/student/summary/")); } catch (e) { App.toast(e.message, "danger"); }
  }

  let editingId = null;
  function openTasks(title, text, id) {
    editingId = id; $("tasks-title").textContent = title; $("tasks").value = text;
    $("tasks-form").classList.remove("was-validated");
    bootstrap.Modal.getOrCreateInstance($("tasks-modal")).show();
  }

  $("btn-in").addEventListener("click", async () => {
    try { await App.api("/api/student/clock-in/", { method: "POST" }); App.toast("Clocked in."); load(); }
    catch (e) { App.toast(e.message, "danger"); }
  });
  $("btn-out").addEventListener("click", () => openTasks("Clock out – what did you do today?", "", null));
  $("logs-body").addEventListener("click", (ev) => {
    const id = ev.target.dataset.edit;
    if (id) openTasks("Fix your log and resubmit", logs.get(+id).tasks, +id);
  });

  $("tasks-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target;
    form.classList.add("was-validated");
    if (!form.checkValidity()) return;                       // layer 1: client side
    try {                                                    // layer 2: server validates again
      const url = editingId ? `/api/student/logs/${editingId}/resubmit/` : "/api/student/clock-out/";
      await App.api(url, { method: "POST", json: { tasks: $("tasks").value } });
      bootstrap.Modal.getInstance($("tasks-modal")).hide();
      App.toast("Saved. Waiting for advisor approval."); load();
    } catch (e) { App.showFieldErrors(form, e.fields); App.toast(e.message, "danger"); }
  });

  load();
})();
