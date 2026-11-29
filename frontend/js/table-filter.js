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

  function apply() {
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
        section.hidden = !any;
      });

    empty.classList.toggle("hidden", !(term || status) || visible > 0 || !dataRows.length);
  }

  search.addEventListener("input", apply);
  if (select) select.addEventListener("change", apply);
  new MutationObserver(apply).observe(tbody, { childList: true });
}
