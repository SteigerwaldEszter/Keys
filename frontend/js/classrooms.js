function initClassrooms(user) {
  const isAdmin = hasRole(user, "Admin");
  const alertEl = document.getElementById("classroom-alert");
  const tbody = document.getElementById("classroom-rows");
  const formBox = document.getElementById("classroom-form-box");
  const form = document.getElementById("classroom-form");
  const idInput = document.getElementById("classroom-id");
  const modeInput = document.getElementById("classroom-mode");

  if (isAdmin) {
    formBox.classList.remove("hidden");
  }

  function showAlert(message, ok = false) {
    alertEl.textContent = message;
    alertEl.classList.add("visible");
    alertEl.classList.toggle("ok", ok);
  }

  const toolsBox = document.getElementById("classroom-tools");

  async function renderTools(selected = []) {
    const data = await api("/api/tool/list");
    const tools = (data.tools || []).sort((a, b) => a.name.localeCompare(b.name, "hu"));
    const chosen = new Map(selected.map((item) => [item.id, item.quantity]));
    toolsBox.innerHTML = "";
    if (!tools.length) {
      toolsBox.innerHTML = `<p class="muted">Még nincs felvett eszköz.</p>`;
      return;
    }
    tools.forEach((tool) => {
      const row = document.createElement("div");
      row.className = "tool-row";
      row.innerHTML = `
        <input type="checkbox" id="classroom-tool-${tool.id}" />
        <label for="classroom-tool-${tool.id}">${escapeHtml(tool.name)}</label>
        <input type="number" min="1" value="1" aria-label="${escapeHtml(tool.name)} darabszám" />
      `;
      const [checkbox, , quantity] = row.querySelectorAll("input, label");
      row.dataset.toolId = tool.id;
      checkbox.checked = chosen.has(tool.id);
      quantity.value = chosen.get(tool.id) || 1;
      quantity.disabled = !checkbox.checked;
      checkbox.addEventListener("change", () => {
        quantity.disabled = !checkbox.checked;
      });
      toolsBox.appendChild(row);
    });
  }

  function selectedTools() {
    return [...toolsBox.querySelectorAll(".tool-row")].map((row) => {
      const [checkbox, quantity] = row.querySelectorAll("input");
      return {
        id: Number(row.dataset.toolId),
        quantity: checkbox.checked ? Math.max(1, Number(quantity.value) || 1) : 0,
      };
    });
  }

  function toolsPayload(tools) {
    return {
      tools_ids: tools.map((tool) => tool.id),
      tool_quantity: tools.map((tool) => tool.quantity),
      tool_active: tools.map(() => true),
    };
  }

  function resetForm() {
    form.reset();
    modeInput.value = "create";
    idInput.readOnly = false;
    document.getElementById("classroom-type-id").required = true;
    document.getElementById("classroom-submit").textContent = "Terem létrehozása";
    renderTools().catch((error) => showAlert(error.message));
  }

  function fillTypeOptions(classrooms) {
    const select = document.getElementById("classroom-type-id");
    const previous = select.value;
    const types = new Map();
    classrooms.forEach((room) => {
      if (room.room_type_id != null) {
        types.set(String(room.room_type_id), room.room_type || `#${room.room_type_id}`);
      }
    });
    select.innerHTML = "";
    [...types.entries()]
      .sort((a, b) => a[1].localeCompare(b[1], "hu"))
      .forEach(([id, name]) => {
        const option = document.createElement("option");
        option.value = id;
        option.textContent = name;
        select.appendChild(option);
      });
    if (types.has(previous)) {
      select.value = previous;
    }
  }

  async function loadClassrooms() {
    const data = await api("/api/classroom/list");
    const classrooms = data.classrooms || [];
    fillTypeOptions(classrooms);
    tbody.innerHTML = "";

    if (!classrooms.length) {
      tbody.innerHTML = emptyRow(
        5,
        "Még nincs felvett terem.",
        isAdmin ? "Új termet a „Terem felvitele / módosítása” űrlapon vehetsz fel." : ""
      );
      return;
    }

    classrooms.forEach((room) => {
      const tools = Array.isArray(room.tools) ? room.tools.join(", ") : "";
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${room.id}</td>
        <td>${room.capacity ?? ""}</td>
        <td>${room.room_type ?? ""}</td>
        <td>${room.is_active ? "igen" : "nem"}</td>
        <td>${tools}</td>
      `;

      if (isAdmin) {
        const actions = document.createElement("td");
        actions.className = "actions";
        actions.innerHTML = `
          <button class="btn-small btn-secondary" type="button" data-edit>Szerkesztés</button>
          <button class="btn-small btn-danger" type="button" data-delete>Törlés</button>
        `;
        actions.querySelector("[data-edit]").addEventListener("click", () => {
          modeInput.value = "update";
          idInput.value = room.id;
          idInput.readOnly = true;
          document.getElementById("classroom-capacity").value = room.capacity ?? "";
          document.getElementById("classroom-type-id").value = room.room_type_id ?? "";
          document.getElementById("classroom-active").checked = Boolean(room.is_active);
          document.getElementById("classroom-submit").textContent = "Terem mentése";
          api(`/api/classroom/${encodeURIComponent(room.id)}`)
            .then((detail) => renderTools(detail.tools || []))
            .catch((error) => showAlert(error.message));
        });
        actions.querySelector("[data-delete]").addEventListener("click", async () => {
          if (!confirm(`Törlöd a(z) ${room.id} termet?`)) return;
          try {
            await api(`/api/classroom/${encodeURIComponent(room.id)}`, { method: "DELETE" });
            showAlert("A terem törölve lett.", true);
            await loadClassrooms();
          } catch (error) {
            showAlert(error.message);
          }
        });
        tr.appendChild(actions);
      } else {
        tr.insertAdjacentHTML("beforeend", "<td></td>");
      }

      tbody.appendChild(tr);
    });
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const mode = modeInput.value;
    const roomId = idInput.value.trim();
    const payload = {
      capacity: Number(document.getElementById("classroom-capacity").value),
    };
    const tools = selectedTools();

    try {
      if (mode === "create") {
        payload.id = roomId;
        payload.type_id = Number(document.getElementById("classroom-type-id").value);
        payload.tool_ids = tools.filter((tool) => tool.quantity > 0).map((tool) => tool.id);
        await api("/api/classroom/create", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        if (tools.some((tool) => tool.quantity > 1)) {
          await api(`/api/classroom/update/${encodeURIComponent(roomId)}`, {
            method: "PUT",
            body: JSON.stringify(toolsPayload(tools.filter((tool) => tool.quantity > 0))),
          });
        }
        showAlert("A terem létrejött.", true);
      } else {
        payload.is_active = document.getElementById("classroom-active").checked;
        const typeId = document.getElementById("classroom-type-id").value;
        if (typeId) {
          payload.room_type_id = Number(typeId);
        }
        Object.assign(payload, toolsPayload(tools));
        await api(`/api/classroom/update/${encodeURIComponent(roomId)}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        showAlert("A terem frissítve lett.", true);
      }
      resetForm();
      await loadClassrooms();
    } catch (error) {
      showAlert(error.message);
    }
  });

  document.getElementById("classroom-reset").addEventListener("click", resetForm);

  if (isAdmin) {
    renderTools().catch((error) => showAlert(error.message));
  }

  loadClassrooms().catch((error) => showAlert(error.message));
}
