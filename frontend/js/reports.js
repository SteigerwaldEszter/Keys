const REPORTS_BASE = "/api/reports";

const AUDIT_ACTION_LABELS = {
    LOGIN_SUCCESS: "Sikeres bejelentkezés",
    LOGIN_FAILED: "Sikertelen bejelentkezés",
    LOGOUT_REQUESTED: "Kijelentkezés",
    ACCESS_DENIED: "Hozzáférés megtagadva",
    USER_CREATED: "Felhasználó létrehozása",
    USER_ROLES_UPDATED: "Szerepkörök módosítása",
    USER_DEACTIVATED: "Felhasználó letiltása",
    KEY_CREATED: "Kulcs létrehozása",
    KEY_UPDATED: "Kulcs módosítása",
    KEY_DELETED: "Kulcs törlése",
    KEY_CHECKOUT: "Kulcskiadás",
    KEY_RETURN: "Kulcs visszavétele",
    KEY_PIN_FAILED: "Hibás PIN-kód",
    KEY_RETURN_OVERDUE: "Késedelmes kulcsvisszahozás",
    MASTER_KEY_CHECKOUT: "Mesterkulcs kiadása",
    MASTER_KEY_RETURN: "Mesterkulcs visszavétele",
    MASTER_KEY_USER_GRANTED: "Mesterkulcs-jog megadása",
    MASTER_KEY_USER_REVOKED: "Mesterkulcs-jog visszavonása",
    MASTER_KEY_ROOM_ASSIGNED: "Terem hozzáadása mesterkulcshoz",
    MASTER_KEY_ROOM_REMOVED: "Terem eltávolítása mesterkulcsból",
    MASTER_KEY_ACCESS_DENIED: "Mesterkulcs megtagadva",
    BOOKING_CREATED: "Foglalás létrehozása",
    BOOKING_UPDATED: "Foglalás módosítása",
    BOOKING_CANCELLED: "Foglalás lemondása",
    BOOKING_COMPLETED: "Foglalás lezárása",
    BOOKING_NO_SHOW: "Nem jelent meg",
    BOOKING_DELETED: "Foglalás törlése",
    RESERVATION_RESCHEDULED_FOR_MAINTENANCE: "Foglalás áthelyezése karbantartás miatt",
    CLASSROOM_CREATED: "Terem létrehozása",
    CLASSROOM_UPDATED: "Terem módosítása",
    CLASSROOM_DEACTIVATED: "Terem inaktiválása",
    TOOL_CREATED: "Eszköz létrehozása",
    TOOL_DELETED: "Eszköz törlése",
    MAINTENANCE_CREATED: "Karbantartás rögzítése",
    MAINTENANCE_DELETED: "Karbantartás törlése",
    ISSUE_CREATED: "Hibajegy létrehozása",
    ISSUE_UPDATED: "Hibajegy módosítása",
};

function auditActionLabel(action) {
    return AUDIT_ACTION_LABELS[action] || String(action ?? "");
}

function initReports(user) {
    if (!hasRole(user, "Director")) return;

    const alertEl = document.getElementById("report-alert");
    const trafficPeriod = document.getElementById("traffic-period");
    const trafficDate = document.getElementById("traffic-date");
    const trafficFrom = document.getElementById("traffic-from");
    const trafficTo = document.getElementById("traffic-to");
    const trafficSummary = document.getElementById("traffic-summary");
    const trafficRows = document.getElementById("traffic-rows");
    const utilizationFrom = document.getElementById("utilization-from");
    const utilizationTo = document.getElementById("utilization-to");
    const utilizationRows = document.getElementById("utilization-rows");
    const auditRows = document.getElementById("audit-rows");
    const auditUser = document.getElementById("audit-user-id");
    const auditAction = document.getElementById("audit-action");
    const auditUsers = new Map();

    Object.entries(AUDIT_ACTION_LABELS)
        .sort((a, b) => a[1].localeCompare(b[1], "hu"))
        .forEach(([value, label]) => auditAction.add(new Option(label, value)));

    function showAlert(message, ok = false) {
        alertEl.textContent = message;
        alertEl.classList.add("visible");
        alertEl.classList.toggle("ok", ok);
    }

    function hideAlert() {
        alertEl.classList.remove("visible");
    }

    function toDateInput(date) {
        const month = String(date.getMonth() + 1).padStart(2, "0");
        const day = String(date.getDate()).padStart(2, "0");
        return `${date.getFullYear()}-${month}-${day}`;
    }

    async function loadUsage() {
        const data = await api(`${REPORTS_BASE}/reports/usage`);
        document.getElementById("stat-total").textContent = data.total_keys ?? "–";
        document.getElementById("stat-issued").textContent = data.handed_out_keys ?? "–";
        document.getElementById("stat-available").textContent = data.available_keys ?? "–";
    }

    async function loadTraffic() {
        const params = new URLSearchParams({ period: trafficPeriod.value });
        if (trafficPeriod.value === "range") {
            if (!trafficFrom.value || !trafficTo.value) {
                throw new Error("Add meg a forgalmi kimutatás időszakát.");
            }
            params.set("date_from", trafficFrom.value);
            params.set("date_to", trafficTo.value);
        } else {
            if (!trafficDate.value) {
                throw new Error("Válassz dátumot a forgalmi kimutatáshoz.");
            }
            params.set("date", trafficDate.value);
        }
        const data = await api(`${REPORTS_BASE}/reports/traffic?${params}`);
        const periodLabel = { week: "Heti", range: "Időszaki" }[data.period] || "Napi";
        trafficSummary.textContent =
            `${periodLabel} forgalom (${data.start_date} – ${data.end_date}): ` +
            `${data.issue_count} kiadás, ${data.return_count} visszavétel, ` +
            `${data.movement_count} összes kulcsmozgás.`;

        trafficRows.innerHTML = "";
        (data.days || []).forEach((item) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
        <td>${escapeHtml(item.date)}</td>
        <td>${item.issue_count}</td>
        <td>${item.return_count}</td>
        <td>${item.movement_count}</td>
      `;
            trafficRows.appendChild(tr);
        });
        if (!trafficRows.children.length) {
            trafficRows.innerHTML = emptyRow(4, "Nincs kulcsmozgás ebben az időszakban.");
        }
    }

    async function loadUtilization() {
        if (!utilizationFrom.value || !utilizationTo.value) {
            throw new Error("Add meg a teremkihasználtság vizsgált időszakát.");
        }
        const params = new URLSearchParams({
            date_from: utilizationFrom.value,
            date_to: utilizationTo.value,
        });
        const data = await api(`${REPORTS_BASE}/reports/utilization?${params}`);
        utilizationRows.innerHTML = "";

        (data.rooms || []).forEach((room) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
        <td>${escapeHtml(room.room_id)}</td>
        <td>${room.reservation_count}</td>
        <td>${Number(room.booked_hours).toFixed(2)}</td>
        <td>${Number(room.maintenance_hours).toFixed(2)}</td>
        <td>${Number(room.available_hours).toFixed(2)}</td>
        <td>${Number(room.utilization_percent).toFixed(2)}%</td>
      `;
            utilizationRows.appendChild(tr);
        });
        if (!utilizationRows.children.length) {
            utilizationRows.innerHTML = emptyRow(6, "Nincs aktív terem a megadott időszakhoz.");
        }
    }

    async function loadMissingKeys() {
        const rows = (await api(`${REPORTS_BASE}/reports/missing-keys`)) || [];
        const tbody = document.getElementById("missing-key-rows");
        tbody.innerHTML = "";

        if (!rows.length) {
            tbody.innerHTML = emptyRow(5, "Nincs lejárt, vissza nem hozott kulcs.");
            return;
        }

        rows.forEach((row) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
        <td>${escapeHtml(row.key_name ?? row.key_id)}</td>
        <td>${escapeHtml(row.room_id)}</td>
        <td>${row.reservation_id ?? ""}</td>
        <td>${formatDateTime(row.end_time)}</td>
        <td>${escapeHtml(row.handler_name ?? row.handler_id ?? "")}</td>
      `;
            tbody.appendChild(tr);
        });
    }

    function auditFilterParams() {
        const params = new URLSearchParams({ limit: "500" });
        const userId = auditUser.value;
        const action = auditAction.value;
        const dateFrom = document.getElementById("audit-date-from").value;
        const dateTo = document.getElementById("audit-date-to").value;
        if (userId) params.set("user_id", userId);
        if (action) params.set("action", action);
        if (dateFrom) params.set("date_from", dateFrom);
        if (dateTo) params.set("date_to", dateTo);
        return params;
    }

    function renderAuditUsers() {
        const selected = auditUser.value;
        const users = [...auditUsers].sort((a, b) => a[1].localeCompare(b[1], "hu"));
        auditUser.innerHTML =
            '<option value="">Bármely felhasználó</option>' +
            users.map(([id, name]) => `<option value="${escapeHtml(id)}">${escapeHtml(name)}</option>`).join("");
        auditUser.value = selected;
    }

    async function loadAuditLogs() {
        const rows = (await api(`${REPORTS_BASE}/audit-logs?${auditFilterParams()}`)) || [];
        const before = auditUsers.size;
        rows.forEach((row) => {
            if (row.user_id !== null && row.user_id !== undefined) {
                auditUsers.set(String(row.user_id), row.user_name || `#${row.user_id}`);
            }
        });
        if (auditUsers.size !== before) renderAuditUsers();
        auditRows.innerHTML = "";

        if (!rows.length) {
            auditRows.innerHTML = emptyRow(6, "Nincs a szűrésnek megfelelő naplóbejegyzés.", "Próbálj tágabb dátumot, vagy használd a „Szűrők törlése” gombot.");
            return;
        }

        rows.forEach((row) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
        <td class="nowrap">${formatDateTime(row.timestamp)}</td>
        <td class="nowrap">${row.user_id == null ? '<span class="muted">–</span>' : escapeHtml(row.user_name ?? row.user_id)}</td>
        <td><span class="badge" title="${escapeHtml(row.action)}">${escapeHtml(auditActionLabel(row.action))}</span></td>
        <td>${escapeHtml(row.entity_name)} ${escapeHtml(row.entity_value)}</td>
        <td class="mono">${escapeHtml(row.old_value)}</td>
        <td class="mono">${escapeHtml(row.new_value)}</td>
      `;
            auditRows.appendChild(tr);
        });
    }

    async function loadAll() {
        hideAlert();
        try {
            await Promise.all([
                loadUsage(),
                loadTraffic(),
                loadUtilization(),
                loadMissingKeys(),
                loadAuditLogs(),
            ]);
        } catch (error) {
            showAlert(error.message);
        }
    }

    const today = new Date();
    trafficDate.value = toDateInput(today);
    trafficFrom.value = toDateInput(new Date(today.getFullYear(), today.getMonth(), 1));
    trafficTo.value = toDateInput(today);

    trafficPeriod.addEventListener("change", () => {
        const range = trafficPeriod.value === "range";
        document.getElementById("traffic-date-wrap").classList.toggle("hidden", range);
        document.getElementById("traffic-from-wrap").classList.toggle("hidden", !range);
        document.getElementById("traffic-to-wrap").classList.toggle("hidden", !range);
    });
    utilizationFrom.value = toDateInput(new Date(today.getFullYear(), today.getMonth(), 1));
    utilizationTo.value = toDateInput(new Date(today.getFullYear(), today.getMonth() + 1, 0));

    document.getElementById("traffic-apply").addEventListener("click", () => {
        hideAlert();
        loadTraffic().catch((error) => showAlert(error.message));
    });
    document.getElementById("utilization-apply").addEventListener("click", () => {
        hideAlert();
        loadUtilization().catch((error) => showAlert(error.message));
    });
    document.getElementById("audit-apply").addEventListener("click", () => {
        hideAlert();
        loadAuditLogs().catch((error) => showAlert(error.message));
    });
    document.getElementById("audit-reset").addEventListener("click", () => {
        auditUser.value = "";
        auditAction.value = "";
        document.getElementById("audit-date-from").value = "";
        document.getElementById("audit-date-to").value = "";
        hideAlert();
        loadAuditLogs().catch((error) => showAlert(error.message));
    });
    document.getElementById("report-refresh").addEventListener("click", loadAll);
    loadAll();
}
