(() => {
  const busy = new Set();
  const busyForms = new Set();

  function lockIfWriting(elements, startedBefore) {
    setTimeout(() => {
      if (apiWrites.started === startedBefore || apiWrites.pending === 0) return;
      elements.forEach((element) => {
        if (element.disabled) return;
        element.disabled = true;
        if (element.tagName === "BUTTON") element.classList.add("is-busy");
        element.setAttribute("aria-busy", "true");
        busy.add(element);
      });
    }, 0);
  }

  document.addEventListener(
    "submit",
    (event) => {
      const form = event.target;
      if (busyForms.has(form)) {
        event.preventDefault();
        event.stopImmediatePropagation();
        return;
      }
      const startedBefore = apiWrites.started;
      setTimeout(() => {
        if (apiWrites.started !== startedBefore && apiWrites.pending > 0) busyForms.add(form);
      }, 0);
      lockIfWriting([...form.querySelectorAll('button[type="submit"], button:not([type])')], startedBefore);
    },
    true
  );

  document.addEventListener(
    "click",
    (event) => {
      const button = event.target.closest("button");
      if (!button || button.type === "submit") return;
      lockIfWriting([button], apiWrites.started);
    },
    true
  );

  document.addEventListener(
    "change",
    (event) => {
      if (event.target.tagName !== "SELECT" || event.target.closest("form")) return;
      lockIfWriting([event.target], apiWrites.started);
    },
    true
  );

  document.addEventListener("api-writes-done", () => {
    busy.forEach((element) => {
      element.disabled = false;
      element.classList.remove("is-busy");
      element.removeAttribute("aria-busy");
    });
    busy.clear();
    busyForms.clear();
  });
})();
