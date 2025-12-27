async function pollStatusOnce() {
  try {
    const resp = await fetch("/api/status", { cache: "no-store" });
    const data = await resp.json();

    const statusEl = document.getElementById("crawl-status");
    const statsEl = document.getElementById("crawl-stats");

    if (!statusEl || !statsEl) return;

    if (!data.has_crawl) {
      statusEl.textContent = "none";
      statusEl.className = "badge text-bg-secondary";
      statsEl.innerHTML = "<div>No crawl yet.</div>";
      return;
    }

    statusEl.textContent = data.status;
    statusEl.className = "badge " + (data.status.includes("running") ? "text-bg-warning" : "text-bg-success");

    const s = data.stats || {};
    statsEl.innerHTML = `
      <div><strong>Profile:</strong> ${data.profile_name || ""}</div>
      <div><strong>Jobs upserted:</strong> ${s.jobs_upserted ?? 0}</div>
      <div><strong>Items seen:</strong> ${s.items_seen ?? 0}</div>
      <div><strong>Errors:</strong> ${s.errors ?? 0}</div>
    `;
  } catch (e) {
    // ignore transient errors
  }
}

function startPolling() {
  if (!window.JOBCRAWLER_POLL_STATUS) return;
  pollStatusOnce();
  setInterval(pollStatusOnce, 2500);
}

document.addEventListener("DOMContentLoaded", startPolling);

