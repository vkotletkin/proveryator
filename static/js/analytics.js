const statsGrid = document.getElementById("statsGrid");
const starBars = document.getElementById("starBars");
const dayChart = document.getElementById("dayChart");
const hardBody = document.getElementById("hardBody");
const recentBody = document.getElementById("recentBody");
const MAX_STARS = 3;

function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function formatWhen(iso) {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    return d.toLocaleString("ru-RU", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

async function load() {
  const res = await fetch("/api/analytics");
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Ошибка загрузки");

  const s = data.summary;
  statsGrid.innerHTML = [
    ["Выучено", `${s.mastered} / ${s.total}`],
    ["Прогресс", `${s.percent}%`],
    ["Попытки", data.total_attempts],
    ["Точность", `${data.accuracy}%`],
    ["Ошибки", data.wrong_attempts],
    ["В работе", s.remaining],
  ]
    .map(
      ([label, value]) => `
      <div class="stat-card">
        <div class="value">${escapeHtml(String(value))}</div>
        <div class="label">${label}</div>
      </div>`
    )
    .join("");

  const dist = data.star_distribution || {};
  const maxCount = Math.max(1, ...Object.values(dist).map(Number));
  starBars.innerHTML = Array.from({ length: MAX_STARS + 1 }, (_, star) => {
    const count = Number(dist[String(star)] || 0);
    const pct = Math.round((count / maxCount) * 100);
    return `
      <div class="row">
        <div>${"★".repeat(star)}${"☆".repeat(MAX_STARS - star)}</div>
        <div class="track"><div class="fill" style="width:${pct}%"></div></div>
        <div>${count}</div>
      </div>`;
  }).join("");

  const days = data.by_day || [];
  if (!days.length) {
    dayChart.innerHTML = `<div class="empty" style="width:100%">Пока нет попыток</div>`;
  } else {
    const maxAttempts = Math.max(1, ...days.map((d) => d.attempts || 0));
    dayChart.innerHTML = days
      .map((d) => {
        const attempts = d.attempts || 0;
        const correct = d.correct || 0;
        const height = Math.round((attempts / maxAttempts) * 100);
        const okH = attempts ? Math.round((correct / attempts) * height) : 0;
        const badH = height - okH;
        const label = String(d.day || "").slice(5);
        return `
          <div class="day-col" title="${escapeHtml(d.day)}: ${attempts} попыток">
            <div class="stack">
              <div class="bad-part" style="height:${badH}%"></div>
              <div class="ok-part" style="height:${okH}%"></div>
            </div>
            <div class="day-label">${escapeHtml(label)}</div>
          </div>`;
      })
      .join("");
  }

  const hard = data.hard_words || [];
  hardBody.innerHTML = hard.length
    ? hard
        .map(
          (w) => `
      <tr>
        <td>${escapeHtml(w.text)}</td>
        <td>${w.fails}</td>
        <td>${w.correct_count}</td>
        <td>${w.stars}</td>
      </tr>`
        )
        .join("")
    : `<tr><td colspan="4" class="empty">Пока нет трудных слов — отлично</td></tr>`;

  const recent = data.recent_attempts || [];
  recentBody.innerHTML = recent.length
    ? recent
        .map(
          (a) => `
      <tr>
        <td>${escapeHtml(formatWhen(a.created_at))}</td>
        <td>${escapeHtml(a.text)}</td>
        <td>${a.correct ? "✓ верно" : "✗ ошибка"}</td>
      </tr>`
        )
        .join("")
    : `<tr><td colspan="3" class="empty">Истории пока нет</td></tr>`;
}

load().catch((err) => {
  statsGrid.innerHTML = `<div class="empty">${escapeHtml(err.message)}</div>`;
});
