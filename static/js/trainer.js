const VOWELS = new Set("аеиоуыэюяёАЕИОУЫЭЮЯЁ".split(""));
const MAX_STARS = 3;

const els = {
  trainer: document.getElementById("trainer"),
  stars: document.getElementById("stars"),
  letters: document.getElementById("letters"),
  status: document.getElementById("status"),
  barFill: document.getElementById("barFill"),
  progressLabel: document.getElementById("progressLabel"),
  done: document.getElementById("done"),
  resetBtn: document.getElementById("resetBtn"),
  doneReset: document.getElementById("doneReset"),
};

let current = null;
let locked = false;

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
    throw new Error(res.statusText || "Ошибка запроса");
  }
  return data;
}

function renderStars(count) {
  els.stars.innerHTML = "";
  for (let i = 0; i < MAX_STARS; i++) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.classList.add("star");
    if (i < count) svg.classList.add("on");
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute(
      "d",
      "M12 2.8l2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 16.7 6.6 19.6l1-6.1L3.2 9.2l6.1-.9L12 2.8z"
    );
    svg.appendChild(path);
    els.stars.appendChild(svg);
  }
}

function setStatus(text, kind) {
  els.status.textContent = text;
  els.status.classList.remove("ok", "bad");
  if (kind) els.status.classList.add(kind);
}

function updateSummary(summary) {
  if (!summary) return;
  const pct = summary.total ? Math.round((summary.mastered / summary.total) * 100) : 0;
  els.barFill.style.width = pct + "%";
  els.progressLabel.textContent = `Выучено ${summary.mastered} из ${summary.total}`;
}

function showDone(summary) {
  els.trainer.classList.add("hidden");
  els.done.classList.add("show");
  updateSummary(summary);
}

function showTrainer() {
  els.done.classList.remove("show");
  els.trainer.classList.remove("hidden");
}

function renderWord(word) {
  current = word;
  locked = false;
  renderStars(word.stars || 0);
  setStatus("Выбери букву, на которую ставится ударение.");

  els.letters.innerHTML = "";
  [...word.text].forEach((ch, index) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "tile";
    btn.textContent = ch.toUpperCase();
    if (VOWELS.has(ch)) {
      btn.classList.add("vowel");
      btn.addEventListener("click", () => onAnswer(index));
    } else {
      btn.disabled = true;
    }
    els.letters.appendChild(btn);
  });
}

async function loadNext() {
  const data = await api("/api/trainer/next");
  updateSummary(data.summary);
  if (data.done || !data.word) {
    showDone(data.summary);
    return;
  }
  showTrainer();
  renderWord(data.word);
}

async function onAnswer(index) {
  if (locked || !current) return;
  locked = true;

  const tiles = [...els.letters.children];
  tiles.forEach((t) => {
    t.disabled = true;
  });

  const data = await api("/api/trainer/answer", {
    method: "POST",
    body: JSON.stringify({ word_id: current.id, chosen_index: index }),
  });

  const result = data.result;
  updateSummary(data.summary);
  renderStars(result.stars);

  if (result.correct) {
    tiles[index].classList.add("correct");
    const mark = document.createElement("span");
    mark.className = "accent-mark";
    tiles[index].appendChild(mark);
    setStatus(result.message, "ok");
  } else {
    tiles[index].classList.add("wrong");
    const right = tiles[result.stress_index];
    right.classList.add("correct");
    const mark = document.createElement("span");
    mark.className = "accent-mark";
    right.appendChild(mark);
    setStatus(result.message, "bad");
  }

  const delay = result.correct ? 700 : 1100;
  setTimeout(() => {
    loadNext().catch((err) => setStatus(err.message, "bad"));
  }, delay);
}

async function resetProgress() {
  if (!confirm("Сбросить весь прогресс и историю ответов?")) return;
  await api("/api/progress/reset", { method: "POST", body: "{}" });
  await loadNext();
}

els.resetBtn.addEventListener("click", () => {
  resetProgress().catch((err) => setStatus(err.message, "bad"));
});
els.doneReset.addEventListener("click", () => {
  resetProgress().catch((err) => setStatus(err.message, "bad"));
});

loadNext().catch((err) => setStatus(err.message, "bad"));
