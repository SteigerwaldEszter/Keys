const TOKEN_KEY = "kulcskezelo_token";

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

const STATUS_LABELS = {
  key: {
    available: ["Elérhető", ""],
    handed_out: ["Kiadva", "badge-muted"],
    taken: ["Kiadva", "badge-muted"],
  },
  reservation: {
    pending: ["Függőben", "badge-muted"],
    active: ["Aktív", ""],
    approved: ["Jóváhagyva", ""],
    completed: ["Lezárult", "badge-muted"],
    cancelled: ["Lemondva", "badge-warn"],
    "no-show": ["Nem jelent meg", "badge-warn"],
    maintenance: ["Karbantartás", "badge-muted"],
  },
};

const ROLE_LABELS = {
  Instructor: "Oktató",
  Receptionist: "Portás",
  Admin: "Adminisztrátor",
  Director: "Igazgató",
};

function roleLabel(role) {
  return ROLE_LABELS[role] || String(role ?? "");
}

async function loadUserNames(user) {
  if (!hasRole(user, "Admin")) return new Map();
  try {
    const data = await api("/api/user/list");
    return new Map((data.users || []).map((item) => [item.id, item.name]));
  } catch {
    return new Map();
  }
}

function userNameCell(names, id, knownName) {
  if (id === null || id === undefined) return "";
  const name = knownName || names.get(id);
  return name ? escapeHtml(name) : escapeHtml(id);
}

function emptyRow(columns, text, hint = "") {
  const hintHtml = hint ? `<span class="empty-hint">${escapeHtml(hint)}</span>` : "";
  return `<tr class="empty-row"><td colspan="${columns}">${escapeHtml(text)}${hintHtml}</td></tr>`;
}

function statusLabel(kind, value) {
  const entry = (STATUS_LABELS[kind] || {})[value];
  return entry ? entry[0] : String(value ?? "");
}

function statusBadge(kind, value) {
  const entry = (STATUS_LABELS[kind] || {})[value];
  const variant = entry ? entry[1] : "badge-muted";
  return `<span class="badge ${variant}">${escapeHtml(statusLabel(kind, value))}</span>`;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getToken();

  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const isWrite = (options.method || "GET").toUpperCase() !== "GET";
  if (isWrite) apiWrites.start();
  apiRequests.pending += 1;
  try {
    return await sendRequest(path, options, headers);
  } finally {
    if (isWrite) apiWrites.finish();
    apiRequests.pending -= 1;
    if (apiRequests.pending === 0) document.dispatchEvent(new Event("api-idle"));
  }
}

const apiRequests = { pending: 0 };

function serverDownError(status) {
  const error = new Error("Nem érhető el a szerver. Ellenőrizd a kapcsolatot, és próbáld újra később.");
  error.status = status;
  error.serverDown = true;
  return error;
}

const NOTICE_KEY = "kulcskezelo_notice";
let sessionEnding = false;

function endExpiredSession() {
  if (!sessionEnding) {
    sessionEnding = true;
    clearToken();
    try {
      sessionStorage.setItem(NOTICE_KEY, "A munkameneted lejárt, jelentkezz be újra.");
    } catch {}
    window.location.href = "login.html";
  }
  return new Promise(() => {});
}

function takeNotice() {
  try {
    const notice = sessionStorage.getItem(NOTICE_KEY);
    sessionStorage.removeItem(NOTICE_KEY);
    return notice;
  } catch {
    return null;
  }
}

const apiWrites = {
  pending: 0,
  started: 0,
  start() {
    this.pending += 1;
    this.started += 1;
  },
  finish() {
    this.pending -= 1;
    if (this.pending === 0) document.dispatchEvent(new Event("api-writes-done"));
  },
};

async function sendRequest(path, options, headers) {
  let response;
  try {
    response = await fetch(path, { ...options, headers });
  } catch {
    throw serverDownError(0);
  }
  if ([502, 503, 504].includes(response.status)) {
    throw serverDownError(response.status);
  }
  if (response.status === 401 && headers.Authorization && !path.startsWith("/api/auth/login")) {
    return endExpiredSession();
  }
  const text = await response.text();
  let data = null;

  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = response.ok ? { message: text } : null;
    }
  }

  if (!response.ok) {
    const message =
      (data && (data.message || data.detail || data.error)) ||
      `${response.status >= 500 ? "Szerverhiba" : "Hiba"} (${response.status})`;
    const error = new Error(typeof message === "string" ? message : JSON.stringify(message));
        error.status = response.status;
    error.data = data;
    throw error;
  }

  return data;
}
