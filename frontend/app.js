const app = document.querySelector("#app");
const startBtn = document.querySelector("#startBtn");
const dashboardBtn = document.querySelector("#dashboardBtn");
const marketBtn = document.querySelector("#marketBtn");
const chatButton = document.querySelector("#chatButton");
const chatPanel = document.querySelector("#chatPanel");

function defaultApiUrl() {
  return ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000"
    : window.location.origin;
}

function demoUserId() {
  const stored = localStorage.getItem("demoUser");
  if (stored) return stored;

  const generated = `portfolio-${crypto.randomUUID()}`;
  localStorage.setItem("demoUser", generated);
  return generated;
}

const state = {
  apiUrl: localStorage.getItem("apiUrl") || defaultApiUrl(),
  demoUser: demoUserId(),
  run: null,
  selected: null,
  glossary: {}
};

function headers() {
  return {
    "Content-Type": "application/json",
    "X-Demo-User": state.demoUser
  };
}

async function api(path, options = {}) {
  const response = await fetch(`${state.apiUrl}${path}`, {
    ...options,
    headers: { ...headers(), ...(options.headers || {}) }
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(error.detail || "Request failed");
  }
  return response.json();
}

function mount(html) {
  app.innerHTML = html;
}

function setDiscoveryMode(enabled) {
  document.body.classList.toggle("is-discovery", enabled);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function withTooltips(text, localTerms = {}) {
  const terms = { ...state.glossary, ...(localTerms || {}) };
  let output = escapeHtml(text);
  Object.entries(terms)
    .sort((a, b) => b[0].length - a[0].length)
    .forEach(([term, definition]) => {
      const pattern = new RegExp(`\\b${escapeRegExp(escapeHtml(term))}\\b`, "gi");
      output = output.replace(pattern, (match) => `<span class="term" tabindex="0" data-tip="${escapeHtml(definition)}">${match}</span>`);
    });
  return output;
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function badge(text, tone = "moss") {
  const styles = {
    moss: "border-moss/30 bg-moss/10 text-moss",
    rust: "border-rust/30 bg-rust/10 text-rust",
    gold: "border-gold/30 bg-gold/10 text-stone-800",
    ink: "border-ink/20 bg-ink/10 text-ink"
  };
  return `<span class="inline-flex border px-2.5 py-1 text-xs font-semibold ${styles[tone]}">${escapeHtml(text)}</span>`;
}

function renderFrame(kicker, title, aside, body) {
  setDiscoveryMode(false);
  mount(`
    <div class="grid gap-8 lg:grid-cols-[260px_1fr]">
      <aside class="border-y border-line py-5 lg:border-y-0 lg:border-r lg:pr-6">
        <p class="text-xs font-semibold uppercase tracking-[0.24em] text-rust">${escapeHtml(kicker)}</p>
        <h2 class="serif mt-2 text-3xl font-semibold leading-tight">${withTooltips(title)}</h2>
        <div class="mt-5 text-sm leading-6 text-smoke">${aside}</div>
      </aside>
      <section>${body}</section>
    </div>
  `);
}

async function loadGlossary() {
  try {
    const data = await api("/glossary");
    state.glossary = data.terms || {};
  } catch {
    state.glossary = {};
  }
}

async function renderDashboard() {
  try {
    setDiscoveryMode(false);
    const profile = await api("/profile");
    const runs = await api("/runs");
    if (!profile.latest_result && runs.runs.length === 0) {
      const template = document.querySelector("#emptyDashboardTemplate");
      mount(template.innerHTML);
      app.querySelector("[data-action='start']").addEventListener("click", startRun);
      return;
    }

    const summary = profile.latest_result?.profileSummary || {
      topSignals: topValues(profile.profile.signals),
      indirectSkills: topValues(profile.profile.indirect_skills),
      workStyle: topValues(profile.profile.big5),
      evidenceSkills: topValues(profile.profile.skills)
    };

    renderFrame(
      "Reader Profile",
      "Your latest edition",
      `<p>Each run adds a little more clarity. The app keeps personal context optional and focuses on practical next steps.</p>`,
      `
        <div class="space-y-6">
          ${profile.latest_result ? resultHero(profile.latest_result) : ""}
          <div class="grid gap-5 md:grid-cols-2">
            ${profilePanel("Pattern signals", summary.topSignals, "moss")}
            ${profilePanel("Everyday strengths", summary.indirectSkills || [], "rust")}
            ${profilePanel("Work style", summary.workStyle, "gold")}
            ${profilePanel("Early skill evidence", summary.evidenceSkills, "ink")}
          </div>
          <article class="border border-line bg-sheet p-5">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <h3 class="serif text-2xl font-semibold">Past issues</h3>
              <button data-action="start" class="bg-ink px-4 py-2 text-sm font-semibold text-sheet hover:bg-moss">New discovery</button>
            </div>
            <div class="mt-4 divide-y divide-line">${runs.runs.map(runRow).join("") || `<p class="text-sm text-smoke">No completed discoveries yet.</p>`}</div>
          </article>
        </div>
      `
    );
    app.querySelector("[data-action='start']")?.addEventListener("click", startRun);
  } catch (error) {
    renderError(error.message);
  }
}

function topValues(values) {
  return Object.entries(values || {})
    .filter(([, value]) => typeof value === "number" && value > 0)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([name, score]) => ({ name: name.replaceAll("_", " "), score }));
}

function profilePanel(title, items, tone) {
  return `
    <article class="border border-line bg-sheet p-5">
      <h3 class="serif text-2xl font-semibold">${escapeHtml(title)}</h3>
      <div class="mt-4 space-y-2">
        ${items?.length ? items.map((item) => `
          <div class="flex items-center justify-between border-b border-line/70 py-2 text-sm">
            <span class="capitalize">${escapeHtml(item.name)}</span>
            ${badge(Number(item.score).toFixed(1), tone)}
          </div>
        `).join("") : `<p class="text-sm leading-6 text-smoke">More evidence needed.</p>`}
      </div>
    </article>
  `;
}

function resultHero(result) {
  const career = result.bestCareer;
  return `
    <article class="border border-ink bg-ink p-6 text-sheet shadow-print">
      <p class="text-xs font-semibold uppercase tracking-[0.24em] text-gold">Recommended Feature</p>
      <h2 class="serif mt-3 text-4xl font-semibold leading-tight">${withTooltips(career.title, career.tooltipTerms)}</h2>
      <p class="mt-3 max-w-3xl leading-7 text-stone-200">${withTooltips(career.fitExplanation, career.tooltipTerms)}</p>
      <div class="mt-5 grid gap-3 md:grid-cols-3">
        <div class="border border-white/20 p-4"><p class="text-sm text-stone-300">Readiness</p><strong class="text-2xl">${career.hiringReadiness?.score || "-"}%</strong></div>
        <div class="border border-white/20 p-4"><p class="text-sm text-stone-300">Demand</p><strong>${escapeHtml(career.jobDemandOutlook?.demand || "Unknown")}</strong></div>
        <div class="border border-white/20 p-4"><p class="text-sm text-stone-300">Remote signal</p><strong>${escapeHtml(career.jobDemandOutlook?.confidence || "Medium")}</strong></div>
      </div>
    </article>
  `;
}

function runRow(run) {
  const title = run.result?.bestCareer?.title || "In-progress discovery";
  return `
    <div class="py-4">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <strong>${withTooltips(title)}</strong>
        ${badge(run.status === "completed" ? "complete" : "open", run.status === "completed" ? "moss" : "gold")}
      </div>
      <p class="mt-1 text-sm text-smoke">${new Date(run.createdAt).toLocaleString()}</p>
    </div>
  `;
}

async function startRun() {
  try {
    state.run = await api("/runs", { method: "POST", body: JSON.stringify({}) });
    if (!state.run.question) {
      throw new Error("Could not start a new discovery question. Please try again.");
    }
    renderQuestion(state.run.question);
  } catch (error) {
    renderError(error.message);
  }
}

function renderQuestion(question) {
  setDiscoveryMode(true);
  state.selected = null;
  const progress = Math.min(100, Math.round((question.progress / question.total) * 100));
  mount(`
    <section class="discovery-screen mx-auto grid max-w-5xl gap-6 lg:grid-cols-[285px_1fr]">
      <aside class="min-h-0 border-y border-line py-4 lg:border-y-0 lg:border-r lg:py-5 lg:pr-6">
        <p class="text-xs font-semibold uppercase tracking-[0.24em] text-rust">${escapeHtml(question.stage)}</p>
        <h2 class="serif mt-3 text-2xl font-semibold leading-tight text-ink lg:text-3xl">${withTooltips(question.prompt, question.technicalTerms)}</h2>
        ${question.context ? `<p class="mt-4 text-sm leading-6 text-smoke">${withTooltips(question.context, question.technicalTerms)}</p>` : ""}
        <div class="mt-5">
          <p class="text-sm text-smoke">Question ${question.progress} of ${question.total} · ${question.confidence}% clarity</p>
          <div class="mt-3 h-1.5 bg-line"><div class="h-1.5 bg-moss" style="width:${progress}%"></div></div>
        </div>
      </aside>
      <article class="question-card flex min-h-0 flex-col border border-line bg-sheet p-3 shadow-print sm:p-4">
        <div id="answerArea" class="answer-area min-h-0 flex-1">${questionInput(question)}</div>
        <div class="mt-3 flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-line pt-3">
          <div class="flex items-center gap-2">
            <button id="backQuestion" class="border border-line bg-sheet px-3 py-1.5 text-lg leading-none hover:border-moss hover:text-moss" aria-label="Previous question">←</button>
            ${question.can_skip ? `<button id="skipQuestion" class="border border-line px-3 py-1.5 text-sm font-medium hover:border-rust hover:text-rust">Prefer not to say</button>` : ""}
          </div>
          <button id="submitAnswer" class="bg-ink px-4 py-2 text-sm font-semibold text-sheet disabled:bg-line disabled:text-smoke" aria-label="Next question">Continue →</button>
        </div>
      </article>
    </section>
  `);
  wireQuestion(question);
}

function questionInput(question) {
  const renderers = {
    slider: sliderInput,
    ranking: dragSortInput,
    drag_sort: dragSortInput,
    timeline_builder: timelineInput,
    chips: chipsInput,
    drop_zone: dropZoneInput,
    budget_allocation: budgetInput,
    card_stack: cardStackInput,
    text_reflection: textInput,
    scenario_cards: cardsInput,
    pairwise: cardsInput
  };
  return (renderers[question.input_type] || cardsInput)(question);
}

function sliderInput(question) {
  state.selected = 50;
  return `
    <div class="bg-paper p-3">
      <input id="sliderAnswer" type="range" min="0" max="100" value="50" class="w-full accent-moss" />
      <div class="mt-2 flex justify-between gap-4 text-sm font-medium text-smoke">
        <span>${withTooltips(question.left_label)}</span>
        <span>${withTooltips(question.right_label)}</span>
      </div>
    </div>
  `;
}

function cardsInput(question) {
  return `<div class="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">${question.choices.map((choice) => choiceButton(choice, question.technicalTerms)).join("")}</div>`;
}

function cardStackInput(question) {
  return `
    <div class="grid gap-2 sm:grid-cols-2">
      ${question.choices.map((choice, index) => `
        <button data-choice="${choice.id}" class="choice block w-full border border-line bg-paper p-2.5 text-left transition hover:border-moss">
          <span class="choice-copy block">${withTooltips(choice.label, question.technicalTerms)}</span>
        </button>
      `).join("")}
    </div>
  `;
}

function chipsInput(question) {
  state.selected = [];
  return `
    <div class="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">${question.choices.map((choice) => choiceButton(choice, question.technicalTerms, true)).join("")}</div>
    <p class="mt-2 text-sm text-smoke">Choose up to ${question.max}.</p>
  `;
}

function dragSortInput(question) {
  state.selected = question.choices.map((choice) => choice.id);
  return `
    <div id="sortableList" class="space-y-2">
      ${question.choices.map((choice, index) => sortableItem(choice, index, question.technicalTerms)).join("")}
    </div>
    <p class="mt-2 text-sm text-smoke">Drag to reorder. On mobile, use Move up or Move down.</p>
  `;
}

function timelineInput(question) {
  return dragSortInput(question);
}

function dropZoneInput(question) {
  state.selected = Object.fromEntries(question.zones.map((zone) => [zone.id, []]));
  return `
    <section class="mb-3 border border-line bg-sheet p-3">
      <h3 class="serif text-base font-semibold">Choices to place</h3>
      <p class="mt-1 text-sm leading-5 text-smoke">Drag into a column. On mobile, tap a choice to move it across the columns.</p>
      <div class="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-4" data-zone-list="tray">
        ${question.choices.map((choice) => dropItem(choice, question.technicalTerms)).join("")}
      </div>
    </section>
    <div id="dropQuestion" class="grid gap-3 lg:grid-cols-3">
      ${question.zones.map((zone) => `
        <section class="drop-zone min-h-24 border border-line bg-paper p-3" data-zone="${zone.id}">
          <h3 class="serif text-base font-semibold">${escapeHtml(zone.label)}</h3>
          <div class="mt-2 space-y-2" data-zone-list="${zone.id}">
          </div>
        </section>
      `).join("")}
    </div>
  `;
}

function budgetInput(question) {
  state.selected = Object.fromEntries(question.choices.map((choice) => [choice.id, 0]));
  return `
    <div class="space-y-2">
      <div class="border border-line bg-paper p-2.5">
        <strong id="budgetRemaining">${question.budget - Object.values(state.selected).reduce((a, b) => a + b, 0)}</strong>
        <span class="text-sm text-smoke"> points remaining</span>
      </div>
      ${question.choices.map((choice) => `
        <label class="budget-row block border-b border-line pb-1.5" data-budget-row="${choice.id}">
          <span class="flex items-center justify-between gap-4">
            <span class="choice-copy">${withTooltips(choice.label, question.technicalTerms)}</span>
            <span data-budget-value="${choice.id}" class="text-sm text-smoke">${state.selected[choice.id]}</span>
          </span>
          <input data-budget="${choice.id}" type="range" min="0" max="${question.budget}" value="${state.selected[choice.id]}" class="mt-1.5 w-full accent-moss" />
        </label>
      `).join("")}
    </div>
  `;
}

function textInput(question) {
  state.selected = "";
  return `
    <label class="block">
      <span class="text-sm font-medium text-smoke">Your reflection</span>
      <div class="relative mt-2">
        <textarea id="reflectionText" rows="4" class="w-full resize-none border border-line bg-paper p-3 pb-14 leading-6 outline-none focus:border-moss" placeholder="A time I enjoyed solving, organizing, creating, or helping was..."></textarea>
        <button id="polishText" type="button" class="absolute bottom-3 right-3 border border-line bg-sheet px-4 py-2 text-sm font-semibold shadow-sm hover:border-moss hover:text-moss">Refine</button>
      </div>
    </label>
    <p id="polishStatus" class="mt-2 text-sm text-smoke">Rough notes or bullet points are welcome. Use Refine to rewrite them clearly before submitting.</p>
    <p class="mt-2 text-sm text-smoke">This is analyzed gently for meaning. It is not a personality diagnosis.</p>
  `;
}

function choiceButton(choice, terms, multi = false) {
  return `
    <button data-choice="${choice.id}" data-multi="${multi}" class="choice border border-line bg-paper p-2.5 text-left transition hover:border-moss hover:bg-sheet">
      <span class="choice-copy block">${withTooltips(choice.label, terms)}</span>
    </button>
  `;
}

function sortableItem(choice, index, terms) {
  return `
    <div class="sort-item border border-line bg-paper p-2.5" data-choice="${choice.id}" draggable="true">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span class="choice-copy">${index + 1}. ${withTooltips(choice.label, terms)}</span>
        <div class="flex gap-2">
          <button data-move="up" class="border border-line px-3 py-1 text-sm font-semibold">Up</button>
          <button data-move="down" class="border border-line px-3 py-1 text-sm font-semibold">Down</button>
        </div>
      </div>
    </div>
  `;
}

function dropItem(choice, terms) {
  if (!choice) return "";
  return `<button class="drop-item choice-copy block w-full border border-line bg-sheet p-2.5 text-left" data-choice="${choice.id}" draggable="true">${withTooltips(choice.label, terms)}</button>`;
}

function wireQuestion(question) {
  const submit = document.querySelector("#submitAnswer");
  const skip = document.querySelector("#skipQuestion");
  const back = document.querySelector("#backQuestion");
  if (skip) skip.addEventListener("click", () => submitAnswer("__skip__"));
  if (back) {
    back.disabled = question.progress <= 1;
    back.classList.toggle("opacity-40", question.progress <= 1);
    back.addEventListener("click", goBackQuestion);
  }

  if (question.input_type === "slider") {
    document.querySelector("#sliderAnswer").addEventListener("input", (event) => {
      state.selected = Number(event.target.value);
    });
  }

  if (["ranking", "drag_sort", "timeline_builder"].includes(question.input_type)) {
    wireSort(question);
  }

  if (question.input_type === "drop_zone") {
    wireDropZones(question);
  }

  if (question.input_type === "budget_allocation") {
    wireBudget(question);
  }

  if (question.input_type === "text_reflection") {
    const text = document.querySelector("#reflectionText");
    const polish = document.querySelector("#polishText");
    const polishStatus = document.querySelector("#polishStatus");
    text.addEventListener("input", () => {
      state.selected = text.value.trim();
      submit.disabled = state.selected.length < (question.min_length || 1);
    });
    polish.addEventListener("click", async () => {
      const original = text.value.trim();
      if (!original) {
        polishStatus.textContent = "Add a few rough thoughts first.";
        text.focus();
        return;
      }
      polish.disabled = true;
      polish.textContent = "Refining...";
      polishStatus.textContent = "Creating a clearer version while keeping your meaning.";
      try {
        const result = await api("/assist/polish", {
          method: "POST",
          body: JSON.stringify({ text: original })
        });
        text.value = result.polishedText.trim();
        state.selected = text.value;
        polishStatus.textContent = result.generatedBy === "gemini" ? "Refined with AI. You can still edit before continuing." : "Refined locally. You can still edit before continuing.";
        updateSubmitState(question);
      } catch (error) {
        polishStatus.textContent = "Could not refine right now. Your original text is still fine.";
      } finally {
        polish.disabled = false;
        polish.textContent = "Refine";
      }
    });
  }

  document.querySelectorAll(".choice").forEach((button) => {
    button.addEventListener("click", () => {
      const isMulti = button.dataset.multi === "true";
      if (isMulti) {
        const max = question.max || 99;
        const exists = state.selected.includes(button.dataset.choice);
        if (exists) {
          state.selected = state.selected.filter((item) => item !== button.dataset.choice);
          button.classList.remove("border-moss", "bg-sheet");
        } else if (state.selected.length < max) {
          state.selected.push(button.dataset.choice);
          button.classList.add("border-moss", "bg-sheet");
        }
      } else {
        state.selected = button.dataset.choice;
        document.querySelectorAll(".choice").forEach((item) => item.classList.remove("border-moss", "bg-sheet"));
        button.classList.add("border-moss", "bg-sheet");
      }
      updateSubmitState(question);
    });
  });

  updateSubmitState(question);
  submit.addEventListener("click", () => submitAnswer());
}

function updateSubmitState(question) {
  const submit = document.querySelector("#submitAnswer");
  if (question.input_type === "budget_allocation") {
    const spent = Object.values(state.selected || {}).reduce((sum, value) => sum + Number(value), 0);
    submit.disabled = spent !== question.budget;
    return;
  }
  if (question.input_type === "drop_zone") {
    const placed = Object.values(state.selected || {}).flat().length;
    submit.disabled = placed !== question.choices.length;
    return;
  }
  if (question.input_type === "text_reflection") {
    submit.disabled = String(state.selected || "").trim().length < (question.min_length || 1);
    return;
  }
  const alwaysReady = ["slider", "ranking", "drag_sort", "timeline_builder", "budget_allocation", "drop_zone"].includes(question.input_type);
  const hasValue = Array.isArray(state.selected) ? state.selected.length > 0 : typeof state.selected === "object" ? state.selected && Object.keys(state.selected).length > 0 : Boolean(state.selected);
  submit.disabled = !alwaysReady && !hasValue;
}

function wireSort(question) {
  const list = document.querySelector("#sortableList");
  let dragged = null;

  list.addEventListener("dragstart", (event) => {
    dragged = event.target.closest(".sort-item");
    dragged?.classList.add("dragging");
  });
  list.addEventListener("dragend", () => {
    dragged?.classList.remove("dragging");
    syncSortState(question);
  });
  list.addEventListener("dragover", (event) => {
    event.preventDefault();
    const after = [...list.querySelectorAll(".sort-item:not(.dragging)")].find((item) => event.clientY <= item.getBoundingClientRect().top + item.offsetHeight / 2);
    if (dragged) list.insertBefore(dragged, after || null);
  });
  list.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    const card = event.target.closest(".sort-item");
    const cards = [...list.querySelectorAll(".sort-item")];
    const index = cards.indexOf(card);
    const target = button.dataset.move === "up" ? index - 1 : index + 1;
    if (target < 0 || target >= cards.length) return;
    if (button.dataset.move === "up") list.insertBefore(card, cards[target]);
    if (button.dataset.move === "down") list.insertBefore(cards[target], card);
    syncSortState(question);
  });
}

function syncSortState(question) {
  state.selected = [...document.querySelectorAll(".sort-item")].map((item) => item.dataset.choice);
  document.querySelectorAll(".sort-item .choice-copy").forEach((item, index) => {
    const choice = question.choices.find((entry) => entry.id === item.closest(".sort-item").dataset.choice);
    item.innerHTML = `${index + 1}. ${withTooltips(choice.label, question.technicalTerms)}`;
  });
}

function wireDropZones(question) {
  let draggedChoice = null;
  document.querySelectorAll(".drop-item").forEach((item) => {
    item.addEventListener("dragstart", () => {
      draggedChoice = item.dataset.choice;
      item.classList.add("dragging");
    });
    item.addEventListener("dragend", () => {
      item.classList.remove("dragging");
      draggedChoice = null;
    });
    item.addEventListener("click", () => moveDropItemToNextZone(item, question));
  });
  document.querySelectorAll(".drop-zone").forEach((zone) => {
    zone.addEventListener("dragover", (event) => event.preventDefault());
    zone.addEventListener("drop", () => {
      if (!draggedChoice) return;
      const item = document.querySelector(`.drop-item[data-choice="${draggedChoice}"]`);
      zone.querySelector("[data-zone-list]").appendChild(item);
      syncDropState(question);
    });
  });
}

function moveDropItemToNextZone(item, question) {
  const zoneIds = ["tray", ...question.zones.map((zone) => zone.id)];
  const current = item.closest("[data-zone-list]").dataset.zoneList;
  const next = zoneIds[(zoneIds.indexOf(current) + 1) % zoneIds.length];
  document.querySelector(`[data-zone-list="${next}"]`).appendChild(item);
  syncDropState(question);
}

function syncDropState(question) {
  state.selected = {};
  question.zones.forEach((zone) => {
    state.selected[zone.id] = [...document.querySelectorAll(`[data-zone-list="${zone.id}"] .drop-item`)].map((item) => item.dataset.choice);
  });
  updateSubmitState(question);
}

function wireBudget(question) {
  document.querySelectorAll("[data-budget]").forEach((input) => {
    input.dataset.previous = input.value;
    input.addEventListener("input", () => {
      const key = input.dataset.budget;
      const previous = Number(input.dataset.previous || 0);
      const requested = Number(input.value);
      const spentWithoutCurrent = Object.entries(state.selected)
        .filter(([id]) => id !== key)
        .reduce((sum, [, value]) => sum + Number(value), 0);
      const allowed = Math.max(0, question.budget - spentWithoutCurrent);
      const nextValue = requested > allowed ? previous : requested;
      state.selected[key] = nextValue;
      input.value = nextValue;
      input.dataset.previous = nextValue;
      document.querySelector(`[data-budget-value="${key}"]`).textContent = nextValue;
      const total = Object.values(state.selected).reduce((sum, value) => sum + Number(value), 0);
      document.querySelector("#budgetRemaining").textContent = question.budget - total;
      updateBudgetRows(question);
      updateSubmitState(question);
    });
  });
  updateBudgetRows(question);
}

function updateBudgetRows(question) {
  const total = Object.values(state.selected).reduce((sum, value) => sum + Number(value), 0);
  const remaining = question.budget - total;
  document.querySelectorAll(".budget-row").forEach((row) => {
    const key = row.dataset.budgetRow;
    const value = Number(state.selected[key] || 0);
    const inactive = remaining === 0 && value === 0;
    row.classList.toggle("opacity-40", inactive);
    row.classList.toggle("grayscale", inactive);
    row.querySelector("input").disabled = inactive;
  });
}

async function submitAnswer(overrideValue) {
  try {
    const value = overrideValue ?? state.selected;
    const data = await api(`/runs/${state.run.id}/answer`, {
      method: "POST",
      body: JSON.stringify({ value })
    });
    if (data.question) {
      renderQuestion(data.question);
      return;
    }
    renderCompleting();
    const result = await api(`/runs/${state.run.id}/complete`, { method: "POST" });
    renderResult(result);
  } catch (error) {
    renderError(error.message);
  }
}

async function goBackQuestion() {
  if (!state.run?.id) return;
  try {
    const data = await api(`/runs/${state.run.id}/back`, { method: "POST", body: JSON.stringify({}) });
    state.run = data;
    if (data.question) {
      renderQuestion(data.question);
    }
  } catch (error) {
    renderError(error.message);
  }
}

function renderCompleting() {
  renderFrame("Final Column", "Writing your recommendation", `<p>The app is translating your everyday evidence into practical career paths.</p>`, `
    <article class="border border-line bg-sheet p-8 text-center shadow-print">
      <div class="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-line border-t-moss"></div>
      <h2 class="serif mt-5 text-3xl font-semibold">Almost ready</h2>
      <p class="mt-2 text-smoke">Your result will include one lead path and two runner-up paths.</p>
    </article>
  `);
}

async function renderResult(result) {
  const cards = [result.bestCareer, ...result.runnerUps];
  const reality = await Promise.all(cards.map((career) => api(`/market/reality-check?role_id=${career.id}`).catch(() => null)));
  renderFrame("Recommendation", "Your career feature", `<p>This is a readiness snapshot, not a hiring guarantee.</p>`, `
    <div class="space-y-6">
      ${resultHero(result)}
      <div class="grid gap-5 lg:grid-cols-3">
        ${cards.map((career, index) => careerCard(career, index, reality[index])).join("")}
      </div>
      <article class="border border-line bg-sheet p-5">
        <h3 class="serif text-2xl font-semibold">Source note</h3>
        <p class="mt-2 text-sm leading-6 text-smoke">${withTooltips(result.marketFrame?.note || "Market signals are educational snapshots, not a hiring guarantee.")}</p>
      </article>
    </div>
  `);
}

function careerCard(career, index, reality) {
  const terms = career.tooltipTerms || {};
  return `
    <article class="border border-line bg-sheet p-5">
      <div class="flex flex-wrap gap-2">${badge(index === 0 ? "Lead path" : `Runner-up ${index}`, index === 0 ? "moss" : "rust")} ${badge(`${career.hiringReadiness?.score || "-"} readiness`, "gold")}</div>
      <h3 class="serif mt-4 text-2xl font-semibold">${withTooltips(career.title, terms)}</h3>
      <p class="mt-2 text-sm leading-6 text-smoke">${withTooltips(career.summary || career.fitExplanation, terms)}</p>
      <p class="mt-3 text-sm leading-6">${withTooltips(career.personalityMatch || "", terms)}</p>
      <div class="mt-4 border-t border-line pt-4">
        <h4 class="font-semibold">Reality check</h4>
        <p class="mt-1 text-sm leading-6 text-smoke">${escapeHtml(reality?.snapshot?.entryLevelSignal || "moderate")} entry signal, ${escapeHtml(reality?.snapshot?.remoteAvailability || career.jobDemandOutlook?.confidence || "Medium")} remote signal.</p>
      </div>
      <div class="mt-4">
        <h4 class="font-semibold">Skill gaps</h4>
        <div class="mt-2 flex flex-wrap gap-2">${(career.skillGaps || []).map((skill) => badge(withTooltips(skill, terms), "ink")).join("") || badge("None detected", "moss")}</div>
      </div>
      <div class="mt-4">
        <h4 class="font-semibold">3-6 month path</h4>
        <ol class="mt-2 list-decimal space-y-1 pl-5 text-sm leading-6 text-smoke">${(career.roadmap || []).map((item) => `<li>${withTooltips(item, terms)}</li>`).join("")}</ol>
      </div>
    </article>
  `;
}

async function renderMarket() {
  try {
    const data = await api("/market/roles");
    renderFrame("Career Map", "The work landscape", `<p>Terms are explained as they appear. Market labels are broad guidance, not promises.</p>`, `
      <div class="grid gap-4 md:grid-cols-2">
        ${data.roles.map((role) => `
          <article class="border border-line bg-sheet p-5">
            <div class="flex flex-wrap gap-2">${badge(role.market.demand, "moss")} ${badge(`${role.market.remote_confidence} remote`, "gold")} ${badge(`${role.market.entry_barrier} barrier`, "rust")}</div>
            <h3 class="serif mt-4 text-2xl font-semibold">${withTooltips(role.title, role.tooltipTerms)}</h3>
            <p class="mt-2 text-sm leading-6 text-smoke">${withTooltips(role.summary, role.tooltipTerms)}</p>
            <div class="mt-3 flex flex-wrap gap-2">${role.skills.slice(0, 5).map((skill) => badge(withTooltips(skill, role.tooltipTerms), "ink")).join("")}</div>
            <button data-role="${role.id}" class="mt-4 border border-line px-4 py-2 text-sm font-semibold hover:border-moss hover:text-moss">View entry positions</button>
            <div id="positions-${role.id}" class="mt-3 hidden bg-paper p-3 text-sm"></div>
          </article>
        `).join("")}
      </div>
    `);
    document.querySelectorAll("[data-role]").forEach((button) => {
      button.addEventListener("click", async () => {
        const roleId = button.dataset.role;
        const box = document.querySelector(`#positions-${roleId}`);
        const positions = await api(`/roles/${roleId}/positions`);
        box.innerHTML = positions.positions.map((position) => `
          <div class="border-b border-line py-2 last:border-b-0">
            <strong>${withTooltips(position.title)}</strong> <span class="text-smoke">(${escapeHtml(position.level)})</span>
            <p class="text-smoke">Skills: ${position.skills.map((skill) => withTooltips(skill)).join(", ")}</p>
            <p class="text-smoke">Proof: ${position.portfolio.map((item) => withTooltips(item)).join(", ")}</p>
          </div>
        `).join("");
        box.classList.toggle("hidden");
      });
    });
  } catch (error) {
    renderError(error.message);
  }
}

function renderError(message) {
  setDiscoveryMode(false);
  mount(`
    <article class="border border-rust bg-sheet p-6">
      <p class="text-xs font-semibold uppercase tracking-[0.24em] text-rust">A note from the desk</p>
      <h2 class="serif mt-2 text-3xl font-semibold">Something needs attention</h2>
      <p class="mt-2 text-smoke">${escapeHtml(message)}</p>
      <button data-action="dashboard" class="mt-5 bg-ink px-4 py-2 text-sm font-semibold text-sheet">Back home</button>
    </article>
  `);
  app.querySelector("[data-action='dashboard']").addEventListener("click", renderDashboard);
}

startBtn.addEventListener("click", startRun);
dashboardBtn.addEventListener("click", renderDashboard);
marketBtn.addEventListener("click", renderMarket);
chatButton.addEventListener("click", () => chatPanel.classList.toggle("hidden"));

await loadGlossary();
renderDashboard();
