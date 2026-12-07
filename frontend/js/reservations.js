function formatDateTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const day = new Date(date);
  day.setHours(0, 0, 0, 0);
  const diff = Math.round((day - today) / 86400000);
  const relative = { "-1": "Tegnap", 0: "Ma", 1: "Holnap" }[diff];
  if (relative) {
    return `${relative} ${date.toLocaleTimeString("hu-HU", { hour: "2-digit", minute: "2-digit" })}`;
  }
  return date.toLocaleString("hu-HU", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

const SLOT_MINUTES = 45;

function durationLabel(slots) {
  const minutes = slots * SLOT_MINUTES;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  const parts = [];
  if (hours) parts.push(`${hours} óra`);
  if (rest) parts.push(`${rest} perc`);
  return `${parts.join(" ")} (${slots} blokk)`;
}

function toApiDateTime(value) {
  if (!value) return value;
  return value.length === 16 ? `${value}:00` : value;
}

const RESERVATION_STATUS_OPTIONS = ["active", "completed", "cancelled", "no-show"];

function initReservations(user) {
  const canCreate = hasRole(user, "Instructor");
  const canStatus = hasAnyRole(user, ["Receptionist", "Admin"]);
  const canDelete = hasAnyRole(user, ["Instructor", "Admin"]);
  const alertEl = document.getElementById("reservation-alert");
  const tbody = document.getElementById("reservation-rows");
  const formBox = document.getElementById("reservation-form-box");
  const form = document.getElementById("reservation-form");

  if (canCreate) {
    formBox.classList.remove("hidden");
  } else {
    formBox.parentElement.parentElement.classList.remove("grid-2");
  }
  if (!canDelete) {
    document.getElementById("reservation-actions-head").remove();
  }
  setupTableFilter(
    "reservation-rows",
    RESERVATION_STATUS_OPTIONS.map((status) => statusLabel("reservation", status))
  );

  const slotsSelect = document.getElementById("reservation-slots");
  const startInput = document.getElementById("reservation-start");
  const endHint = document.getElementById("reservation-end");

  for (let slots = 1; slots <= 6; slots += 1) {
    const option = document.createElement("option");
    option.value = slots;
    option.textContent = durationLabel(slots);
    slotsSelect.appendChild(option);
  }

  function updateEndHint() {
    const start = new Date(startInput.value);
    if (!startInput.value || Number.isNaN(start.getTime())) {
      endHint.textContent = "";
      return;
    }
    const end = new Date(start.getTime() + Number(slotsSelect.value) * SLOT_MINUTES * 60000);
    endHint.textContent = `Vége: ${formatDateTime(end)}`;
  }

  function toLocalInputValue(date) {
    const pad = (value) => String(value).padStart(2, "0");
    return (
      `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
      `T${pad(date.getHours())}:${pad(date.getMinutes())}`
    );
  }

  function refreshStartMin() {
    startInput.min = toLocalInputValue(new Date());
  }

  function setDefaultStart() {
    const next = new Date();
    next.setMinutes(0, 0, 0);
    next.setHours(next.getHours() + 1);
    refreshStartMin();
    startInput.value = toLocalInputValue(next);
    updateEndHint();
  }

  startInput.addEventListener("focus", refreshStartMin);
  startInput.addEventListener("input", updateEndHint);
  slotsSelect.addEventListener("change", updateEndHint);
  setDefaultStart();

  function showAlert(message, ok = false) {
    alertEl.textContent = message;
    alertEl.classList.add("visible");
    alertEl.classList.toggle("ok", ok);
  }

  const roomSelect = document.getElementById("reservation-room-id");
  const toolFilter = document.getElementById("reservation-tool-filter");
  let rooms = [];

  function renderRoomOptions() {
    const required = [...toolFilter.querySelectorAll("input:checked")].map((input) => input.value);
    const matching = rooms.filter((room) => required.every((tool) => (room.tools || []).includes(tool)));
    const previous = roomSelect.value;
    roomSelect.innerHTML = "";

    if (!matching.length) {
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "Nincs megfelelő terem";
      roomSelect.appendChild(option);
      return;
    }

    matching.forEach((room) => {
      const option = document.createElement("option");
      option.value = room.id;
      option.textContent = `${room.id} (${room.capacity} fő)`;
      roomSelect.appendChild(option);
    });
    if (matching.some((room) => room.id === previous)) {
      roomSelect.value = previous;
    }
  }

  async function loadRooms() {
    const data = await api("/api/classroom/list");
    rooms = data.classrooms || [];
    const tools = [...new Set(rooms.flatMap((room) => room.tools || []))].sort();
    toolFilter.innerHTML = "";

    tools.forEach((tool, index) => {
      const row = document.createElement("div");
      row.className = "checkbox-row";
      const input = document.createElement("input");
      input.id = `reservation-tool-${index}`;
      input.type = "checkbox";
      input.value = tool;
      const label = document.createElement("label");
      label.htmlFor = input.id;
      label.textContent = tool;
      row.append(input, label);
      toolFilter.appendChild(row);
    });
    renderRoomOptions();
  }

  toolFilter.addEventListener("change", renderRoomOptions);

  function statusSelect(item) {
    const select = document.createElement("select");
    select.className = "inline-select";
    select.setAttribute("aria-label", `A(z) #${item.id} foglalás állapota`);
    const values = RESERVATION_STATUS_OPTIONS.includes(item.status)
      ? RESERVATION_STATUS_OPTIONS
      : [item.status, ...RESERVATION_STATUS_OPTIONS];
    values.forEach((value) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = statusLabel("reservation", value);
      select.appendChild(option);
    });
    select.value = item.status;

    select.addEventListener("change", async () => {
      try {
        await api(`/api/reservation/status/${item.id}`, {
          method: "PUT",
          body: JSON.stringify({ status: select.value }),
        });
        showAlert(`A(z) #${item.id} foglalás állapota: ${statusLabel("reservation", select.value)}.`, true);
        await loadReservations();
      } catch (error) {
        select.value = item.status;
        showAlert(error.message);
      }
    });
    return select;
  }

  async function loadReservations() {
    const [data, names] = await Promise.all([api("/api/reservation/list"), loadUserNames(user)]);
    const now = Date.now();
    const time = (value) => new Date(value).getTime();
    const all = data.reservations || [];
    const upcoming = all
      .filter((item) => !(time(item.end_time) < now))
      .sort((a, b) => time(a.start_time) - time(b.start_time));
    const past = all
      .filter((item) => time(item.end_time) < now)
      .sort((a, b) => time(b.start_time) - time(a.start_time));
    const reservations = [...upcoming, ...past];
    const columns = canDelete ? 7 : 6;
    tbody.innerHTML = "";

    if (!reservations.length) {
      tbody.innerHTML = emptyRow(
        columns,
        "Még nincs foglalás.",
        canCreate ? "Termet az „Új foglalás” űrlapon foglalhatsz." : ""
      );
      return;
    }

    reservations.forEach((item, index) => {
      if (index === upcoming.length) {
        tbody.insertAdjacentHTML(
          "beforeend",
          `<tr class="table-section"><td colspan="${columns}">Korábbi foglalások</td></tr>`
        );
      }
      const tr = document.createElement("tr");
      if (index >= upcoming.length) {
        tr.className = "row-past";
      }
      tr.dataset.status = statusLabel("reservation", item.status);
      tr.innerHTML = `
        <td>${item.id}</td>
        <td>${item.room_id ?? ""}</td>
        <td>${userNameCell(names, item.user_id, item.user_name)}</td>
        <td class="nowrap" data-sort="${escapeHtml(item.start_time)}">${formatDateTime(item.start_time)}</td>
        <td class="nowrap" data-sort="${escapeHtml(item.end_time)}">${formatDateTime(item.end_time)}</td>
        <td>${canStatus ? "" : statusBadge("reservation", item.status)}</td>
      `;
      if (canStatus) {
        tr.lastElementChild.appendChild(statusSelect(item));
      }

      if (canDelete) {
        const actions = document.createElement("td");
        actions.className = "actions";
        const button = document.createElement("button");
        button.className = "btn-small btn-danger";
        button.type = "button";
        button.textContent = "Törlés";
        button.addEventListener("click", async () => {
          if (!confirm(`Törlöd a(z) ${item.id} foglalást?`)) return;
          try {
            await api(`/api/reservation/delete/${item.id}`, { method: "DELETE" });
            showAlert("A foglalás törölve lett.", true);
            await loadReservations();
          } catch (error) {
            showAlert(error.message);
          }
        });
        actions.appendChild(button);
        tr.appendChild(actions);
      }

      tbody.appendChild(tr);
    });
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = {
      room_id: document.getElementById("reservation-room-id").value.trim(),
      start_time: toApiDateTime(document.getElementById("reservation-start").value),
      duration_slots: Number(document.getElementById("reservation-slots").value) || 1,
      recurring_weeks: Number(document.getElementById("reservation-weeks").value) || 1,
    };

    try {
      await api("/api/reservation/create", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showAlert("A foglalás létrejött.", true);
      form.reset();
      renderRoomOptions();
      document.getElementById("reservation-weeks").value = 1;
      setDefaultStart();
      await loadReservations();
    } catch (error) {
      showAlert(error.message);
    }
  });

  document.addEventListener("data-refresh", () => {
    loadReservations().catch((error) => showAlert(error.message));
  });

   document.addEventListener("reservations-changed", () => {
    loadReservations().catch((error) => showAlert(error.message));
  });

  loadReservations().catch((error) => showAlert(error.message));
  if (canCreate) {
    loadRooms().catch((error) => showAlert(error.message));
  }
}
