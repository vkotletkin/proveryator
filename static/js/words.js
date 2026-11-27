const body = document.getElementById("wordsBody");
const search = document.getElementById("search");
const addForm = document.getElementById("addForm");
const rawInput = document.getElementById("rawInput");
const flash = document.getElementById("flash");
const countLabel = document.getElementById("countLabel");

const MAX_STARS = 3;
let timer = null;

function showFlash(message, ok) {
  flash.textContent = message;
  flash.classList.add("show");
  flash.classList.toggle("ok", !!ok);
  if (!ok) flash.classList.remove("ok");
  if (ok) {
    setTimeout(() => flash.classList.remove("show"), 2200);
  }
}

async function api(url, options) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options?.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data.detail;
    if (typeof detail === "string") throw new Error(detail);
    if (Array.isArray(detail) && detail[0]?.msg) throw new Error(detail[0].msg);
    throw new Error("Ошибка запроса");
  }
  return data;
}

function starsLabel(n) {
  const filled = Math.min(n || 0, MAX_STARS);
  return "★".repeat(filled) + "☆".repeat(Math.max(0, MAX_STARS - filled));
}

function renderRows(items) {
  if (!items.length) {
    body.innerHTML = `<tr><td colspan="6" class="empty">Слов нет</td></tr>`;
    return;
  }

  body.innerHTML = items
    .map((w) => {
      const mastered = (w.stars || 0) >= MAX_STARS;
      return `
      <tr>
        <td>
          <strong>${escapeHtml(w.text)}</strong>
          ${mastered ? '<span class="badge mastered">выучено</span>' : ""}
        </td>
        <td class="raw-code">${escapeHtml(w.raw)}</td>
        <td>${starsLabel(w.stars)}</td>
        <td>${w.fails || 0}</td>
        <td>${w.attempts || 0}</td>
        <td>
          <button class="btn btn-danger" data-del="${w.id}" type="button">Удалить</button>
        </td>
      </tr>`;
    })
    .join("");
}

function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function loadWords(q) {
  const query = q ? `?q=${encodeURIComponent(q)}` : "";
  const data = await api(`/api/words${query}`);
  countLabel.textContent = `(${data.items.length}${
    data.summary ? ` / всего ${data.summary.total}` : ""
  })`;
  renderRows(data.items);
}

addForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  flash.classList.remove("show");
  try {
    await api("/api/words", {
      method: "POST",
      body: JSON.stringify({ raw: rawInput.value }),
    });
    rawInput.value = "";
    showFlash("Слово добавлено", true);
    await loadWords(search.value.trim());
  } catch (err) {
    showFlash(err.message, false);
  }
});

body.addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-del]");
  if (!btn) return;
  const id = btn.getAttribute("data-del");
  if (!confirm("Удалить это слово?")) return;
  try {
    await api(`/api/words/${id}`, { method: "DELETE" });
    await loadWords(search.value.trim());
  } catch (err) {
    showFlash(err.message, false);
  }
});

search.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    loadWords(search.value.trim()).catch((err) => showFlash(err.message, false));
  }, 200);
});

loadWords().catch((err) => showFlash(err.message, false));
