const REPORTS_BASE = "/api/reports";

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
            trafficRows.innerHTML = '<tr><td colspan="4">Nincs kulcsmozgás ebben az időszakban.</td></tr>';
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
            utilizationRows.innerHTML = '<tr><td colspan="6">Nincs aktív terem a megadott időszakhoz.</td></tr>';
        }
    }

    async function loadMissingKeys() {
        const rows = (await api(`${REPORTS_BASE}/reports/missing-keys`)) || [];
        const tbody = document.getElementById("missing-key-rows");
        tbody.innerHTML = "";

        if (!rows.length) {
            tbody.innerHTML = '<tr><td colspan="5">Nincs lejárt, vissza nem hozott kulcs.</td></tr>';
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
        const userId = document.getElementById("audit-user-id").value.trim();
        const action = document.getElementById("audit-action").value.trim();
        const dateFrom = document.getElementById("audit-date-from").value;
        const dateTo = document.getElementById("audit-date-to").value;
        if (userId) params.set("user_id", userId);
        if (action) params.set("action", action);
        if (dateFrom) params.set("date_from", dateFrom);
        if (dateTo) params.set("date_to", dateTo);
        return params;
    }

    async function loadAuditLogs() {
        const rows = (await api(`${REPORTS_BASE}/audit-logs?${auditFilterParams()}`)) || [];
        auditRows.innerHTML = "";

        if (!rows.length) {
            auditRows.innerHTML = '<tr><td colspan="6">Nincs a szűrésnek megfelelő naplóbejegyzés.</td></tr>';
            return;
        }

        rows.forEach((row) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
        <td class="nowrap">${formatDateTime(row.timestamp)}</td>
        <td>${escapeHtml(row.user_name ?? row.user_id ?? "")}</td>
        <td><span class="badge">${escapeHtml(row.action)}</span></td>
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
        document.getElementById("audit-user-id").value = "";
        document.getElementById("audit-action").value = "";
        document.getElementById("audit-date-from").value = "";
        document.getElementById("audit-date-to").value = "";
        hideAlert();
        loadAuditLogs().catch((error) => showAlert(error.message));
    });
    document.getElementById("report-refresh").addEventListener("click", loadAll);
    loadAll();
}
