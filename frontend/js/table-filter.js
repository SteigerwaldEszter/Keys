function setupTableFilter(tbodyId, statuses = []) {
  const tbody = document.getElementById(tbodyId);
  const table = tbody.closest("table");

  const bar = document.createElement("div");
  bar.className = "table-filter";
  const search = document.createElement("input");
  search.type = "search";
  search.placeholder = "Keresés…";
  search.setAttribute("aria-label", "Keresés a táblázatban");
  bar.appendChild(search);

  let select = null;
  if (statuses.length) {
    select = document.createElement("select");
    select.setAttribute("aria-label", "Szűrés állapotra");
    [["", "Minden állapot"], ...statuses.map((status) => [status, status])].forEach(([value, text]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = text;
      select.appendChild(option);
    });
    bar.appendChild(select);
  }

  const empty = document.createElement("p");
  empty.className = "muted hidden";
  empty.textContent = "Nincs a szűrésnek megfelelő sor.";
  table.before(bar);
  table.after(empty);

  const isDataRow = (tr) => tr.cells.length > 1;

  function rowText(tr) {
    const selected = [...tr.querySelectorAll("select")].map((element) =>
      element.selectedOptions[0] ? element.selectedOptions[0].textContent : ""
    );
    const copy = tr.cloneNode(true);
    copy.querySelectorAll("select").forEach((element, index) => element.replaceWith(selected[index]));
    copy.querySelectorAll("button").forEach((element) => element.remove());
    return copy.textContent.toLocaleLowerCase("hu");
  }

  const headers = [...table.querySelectorAll("thead th")];
  let sortColumn = -1;
  let sortDirection = 1;

  function cellValue(tr, index) {
    const cell = tr.cells[index];
    if (!cell) return "";
    if (cell.dataset.sort !== undefined) return cell.dataset.sort;
    const select = cell.querySelector("select");
    if (select && select.selectedOptions[0]) return select.selectedOptions[0].textContent;
    return cell.textContent.trim();
  }

  function compare(a, b) {
    const number = /^-?\d+(\.\d+)?$/;
    if (number.test(a) && number.test(b)) return Number(a) - Number(b);
    return a.localeCompare(b, "hu", { numeric: true, sensitivity: "base" });
  }

  function sortRows() {
    const rows = [...tbody.rows];
    rows.forEach((tr, index) => {
      if (tr.dataset.order === undefined) tr.dataset.order = index;
    });
    const dataRows = rows.filter(isDataRow);
    if (dataRows.length < 2) return;

    let ordered;
    if (sortColumn < 0) {
      ordered = [...rows].sort((a, b) => a.dataset.order - b.dataset.order);
    } else {
      ordered = [
        ...dataRows.sort(
          (a, b) =>
            sortDirection * compare(cellValue(a, sortColumn), cellValue(b, sortColumn)) ||
            a.dataset.order - b.dataset.order
        ),
        ...rows.filter((tr) => !isDataRow(tr)),
      ];
    }
    observer.disconnect();
    ordered.forEach((tr) => tbody.appendChild(tr));
    observer.observe(tbody, { childList: true });
  }

  function updateHeaders() {
    headers.forEach((th, index) => {
      th.classList.toggle("sorted", index === sortColumn);
      th.dataset.arrow = index === sortColumn ? (sortDirection > 0 ? "▲" : "▼") : "";
      if (th.classList.contains("sortable")) {
        th.setAttribute(
          "aria-sort",
          index === sortColumn ? (sortDirection > 0 ? "ascending" : "descending") : "none"
        );
      }
    });
  }

  headers.forEach((th, index) => {
    if (th.textContent.trim() === "Műveletek") return;
    th.classList.add("sortable");
    th.tabIndex = 0;
    th.title = "Rendezés";
    const toggle = () => {
      if (sortColumn !== index) {
        sortColumn = index;
        sortDirection = 1;
      } else if (sortDirection > 0) {
        sortDirection = -1;
      } else {
        sortColumn = -1;
      }
      updateHeaders();
      apply();
    };
    th.addEventListener("click", toggle);
    th.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        toggle();
      }
    });
  });
  updateHeaders();

  function apply() {
    sortRows();
    const term = search.value.trim().toLocaleLowerCase("hu");
    const status = select ? select.value : "";
    const rows = [...tbody.rows];
    const dataRows = rows.filter(isDataRow);
    let visible = 0;

    dataRows.forEach((tr) => {
      const show = (!term || rowText(tr).includes(term)) && (!status || tr.dataset.status === status);
      tr.hidden = !show;
      if (show) visible += 1;
    });

    rows
      .filter((tr) => tr.classList.contains("table-section"))
      .forEach((section) => {
        let next = section.nextElementSibling;
        let any = false;
        while (next && !next.classList.contains("table-section")) {
          if (!next.hidden) {
            any = true;
            break;
          }
          next = next.nextElementSibling;
        }
        section.hidden = !any || sortColumn >= 0;
      });

    empty.classList.toggle("hidden", !(term || status) || visible > 0 || !dataRows.length);
  }

  search.addEventListener("input", apply);
  if (select) select.addEventListener("change", apply);
  const observer = new MutationObserver(apply);
  observer.observe(tbody, { childList: true });
}
