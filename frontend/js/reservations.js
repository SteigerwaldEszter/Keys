function formatDateTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("hu-HU");
}

function toApiDateTime(value) {
  if (!value) return value;
  return value.length === 16 ? `${value}:00` : value;
}

const RESERVATION_STATUS_OPTIONS = ["pending", "active", "completed", "cancelled", "no-show"];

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
    const data = await api("/api/reservation/list");
    const reservations = data.reservations || [];
    tbody.innerHTML = "";

    if (!reservations.length) {
      tbody.innerHTML = `<tr><td colspan="6">Nincs megjeleníthető foglalás.</td></tr>`;
      return;
    }

    reservations.forEach((item) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${item.id}</td>
        <td>${item.room_id ?? ""}</td>
        <td>${item.user_id ?? ""}</td>
        <td>${formatDateTime(item.start_time)}</td>
        <td>${formatDateTime(item.end_time)}</td>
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
      } else {
        tr.insertAdjacentHTML("beforeend", "<td></td>");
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
      document.getElementById("reservation-slots").value = 1;
      document.getElementById("reservation-weeks").value = 1;
      await loadReservations();
    } catch (error) {
      showAlert(error.message);
    }
  });

   document.addEventListener("reservations-changed", () => {
    loadReservations().catch((error) => showAlert(error.message));
  });

  loadReservations().catch((error) => showAlert(error.message));
  if (canCreate) {
    loadRooms().catch((error) => showAlert(error.message));
  }
}
