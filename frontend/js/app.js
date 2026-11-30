if (!requireAuth()) {
  throw new Error("Nincs bejelentkezve.");
}

const nameEl = document.getElementById("user-name");
const rolesEl = document.getElementById("user-roles");

document.getElementById("logout-button").addEventListener("click", () => {
  logout();
});

function activateTab(tab) {
  const target = tab?.dataset.tab;
  document.querySelectorAll(".tab").forEach((item) => item.classList.toggle("active", item === tab));
  document.querySelectorAll(".panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `panel-${target}`);
  });
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => activateTab(tab));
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
    activateTab(document.querySelector(".tab:not(.hidden)"));
    document.querySelectorAll(".tab:not(.hidden)").forEach((tab) => TAB_INITS[tab.dataset.tab](user));
    showTablesLoading();
  })
  .catch((error) => {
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
