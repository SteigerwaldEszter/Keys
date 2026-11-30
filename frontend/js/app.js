if (!requireAuth()) {
  throw new Error("Nincs bejelentkezve.");
}

const nameEl = document.getElementById("user-name");
const rolesEl = document.getElementById("user-roles");

document.getElementById("logout-button").addEventListener("click", () => {
  logout();
});

function tabSlug(tab) {
  return tab.textContent
    .trim()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/\s+/g, "-");
}

function tabFromHash() {
  const slug = decodeURIComponent(location.hash.slice(1));
  return [...document.querySelectorAll(".tab:not(.hidden)")].find((tab) => tabSlug(tab) === slug);
}

function activateTab(tab) {
  const target = tab?.dataset.tab;
  if (tab) history.replaceState(null, "", `#${tabSlug(tab)}`);
  document.querySelectorAll(".tab").forEach((item) => item.classList.toggle("active", item === tab));
  document.querySelectorAll(".panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `panel-${target}`);
  });
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => activateTab(tab));
});

const SUCCESS_ALERT_MS = 5000;

document.querySelectorAll(".alert").forEach((alert) => {
  let timer = null;
  new MutationObserver(() => {
    clearTimeout(timer);
    if (alert.classList.contains("visible") && alert.classList.contains("ok")) {
      timer = setTimeout(() => alert.classList.remove("visible"), SUCCESS_ALERT_MS);
    }
  }).observe(alert, { attributes: true, attributeFilter: ["class"], childList: true, characterData: true, subtree: true });
});

const LOADING_TABLES = [
  "classroom-rows",
  "key-today-rows",
  "key-rows",
  "reservation-rows",
  "maintenance-rows",
  "tool-rows",
  "issue-rows",
  "user-rows",
  "utilization-rows",
  "missing-key-rows",
  "audit-rows",
];

function showTablesLoading() {
  LOADING_TABLES.forEach((id) => {
    const tbody = document.getElementById(id);
    const tab = document.querySelector(`.tab[data-tab="${tbody.closest(".panel").id.replace("panel-", "")}"]`);
    if (!tab || tab.classList.contains("hidden") || tbody.closest(".hidden")) return;
    const columns = tbody.closest("table").querySelectorAll("thead th").length || 1;
    tbody.innerHTML = `<tr class="loading-row"><td colspan="${columns}" class="muted">Betöltés…</td></tr>`;
  });

  const markFailed = () => {
    setTimeout(() => {
      if (apiRequests.pending > 0) return;
      document.removeEventListener("api-idle", markFailed);
      document.querySelectorAll("tr.loading-row td").forEach((cell) => {
        cell.textContent = "Nem sikerült betölteni.";
      });
    }, 100);
  };
  document.addEventListener("api-idle", markFailed);
}

const AUTO_REFRESH_MS = 60000;

function autoRefresh() {
  if (document.hidden || apiWrites.pending > 0) return;
  const focused = document.activeElement;
  if (focused && focused.matches("input, select, textarea") && !focused.closest(".table-filter")) return;
  const signature = document.getElementById("signature-qr-wrap");
  if (signature && !signature.classList.contains("hidden")) return;
  document.dispatchEvent(new Event("data-refresh"));
}

const TAB_INITS = {
  classrooms: initClassrooms,
  keys: initKeys,
  reservations: initReservations,
  maintenance: initMaintenance,
  tools: initTools,
  issues: initIssues,
  users: initUsers,
  reports: initReports,
};

getMe()
  .then((user) => {
    nameEl.textContent = user.name || `Felhasználó #${user.id}`;
    rolesEl.textContent = (user.roles || []).map(roleLabel).join(", ") || "nincs szerepkör";
    document.querySelectorAll(".tab[data-roles]").forEach((tab) => {
      const allowed = hasAnyRole(user, tab.dataset.roles.split(","));
      tab.classList.toggle("hidden", !allowed);
    });
    activateTab(tabFromHash() || document.querySelector(".tab:not(.hidden)"));
    window.addEventListener("hashchange", () => {
      activateTab(tabFromHash() || document.querySelector(".tab.active"));
    });
    document.querySelectorAll(".tab:not(.hidden)").forEach((tab) => TAB_INITS[tab.dataset.tab](user));
    showTablesLoading();
    if (hasRole(user, "Receptionist")) setInterval(autoRefresh, AUTO_REFRESH_MS);
  })
  .catch((error) => {
    console.error("Alkalmazás inicializálási hiba:", error);
    nameEl.textContent = "";
    const alert = document.getElementById("app-alert");
    alert.textContent = `${error.message} `;
    const retry = document.createElement("button");
    retry.type = "button";
    retry.className = "btn-small btn-secondary";
    retry.textContent = "Újrapróbálás";
    retry.addEventListener("click", () => window.location.reload());
    alert.appendChild(retry);
    alert.classList.add("visible");
  });
