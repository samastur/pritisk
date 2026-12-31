// The readings page: keeps the readings and the choices, and redraws.

import { ask } from "../pritisk/js/confirm.js";
import { Api } from "./api.js";
import { Chart, compareScene, scene, show } from "./charts.js";
import {
  dayNumber,
  formatDay,
  isValidDate,
  resolveRange,
  shiftRange,
  today,
} from "./dates.js";
import {
  clock,
  inOrder,
  mean,
  prepare,
  readingTitle,
  weightedAverages,
  yearsOf,
} from "./stats.js";
import { compareTable, fillMonths, readingsTable } from "./table.js";

const PRESETS = ["30d", "90d", "1y", "all", "compare"];
const DEFAULT_RANGE = "1y";
const STORAGE_KEY = "pritisk.dashboard";

const page = document.getElementById("dashboard");
const byId = (id) => document.getElementById(id);
const api = new Api(page.dataset);
const charts = [...document.querySelectorAll("[data-chart]")].map(
  (card) => new Chart(card, setRange),
);
const addForm = byId("add-form");
const editForm = byId("edit-form");
const editDialog = byId("edit-dialog");
const statusLine = byId("status");

const state = {
  readings: [],
  loaded: false,
  range: rangeFromAddress(),
  editing: null,
  ...storedChoices(),
};

// Choices. The period is part of the address, so that it can be bookmarked
// and survives a reload. The rest belongs to the browser.

function rangeFromAddress() {
  const query = new URLSearchParams(location.search);
  const [from, to] = [query.get("from"), query.get("to")];
  if (isValidDate(from) && isValidDate(to) && from <= to) {
    return { from, to };
  }
  const named = query.get("range");
  return PRESETS.includes(named) || /^\d{4}$/.test(named ?? "") ? named : DEFAULT_RANGE;
}

function setRange(range) {
  state.range = range;
  const query = new URLSearchParams(typeof range === "string" ? { range } : range);
  history.replaceState(null, "", `?${query}`);
  render();
}

function clampWindow(value) {
  const size = Number.parseInt(value, 10);
  return Number.isFinite(size) ? Math.min(60, Math.max(1, size)) : 7;
}

function storedChoices() {
  let stored = {};
  try {
    stored = JSON.parse(localStorage.getItem(STORAGE_KEY)) ?? {};
  } catch {
    // Unreadable; fall back to the defaults.
  }
  return {
    view: stored.view === "table" ? "table" : "charts",
    period: ["morning", "evening"].includes(stored.period) ? stored.period : "",
    average: {
      size: clampWindow(stored.average?.size),
      mode: stored.average?.mode === "days" ? "days" : "readings",
    },
  };
}

function choose(changes) {
  Object.assign(state, changes);
  const { view, period, average } = state;
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ view, period, average }));
  render();
}

// Showing things.

function setText(node, message, isError = false) {
  node.textContent = message;
  node.classList.toggle("error", isError);
}

function render() {
  const now = today(page.dataset.timeZone);
  const readings = state.readings.filter(
    (reading) => !state.period || reading.period === state.period,
  );
  const first = readings[0]?.date;
  const range = resolveRange(state.range, now, first);
  const comparing = state.range === "compare";
  const inRange = (reading) => reading.date >= range.from && reading.date <= range.to;
  const visible = comparing ? readings : readings.filter(inRange);

  renderControls(range, now, first, comparing);
  if (!state.loaded) {
    return;
  }
  renderStatus(readings, visible, range, comparing);
  renderSummary(visible);
  byId("charts").hidden = state.view !== "charts" || !visible.length;
  byId("table").hidden = state.view !== "table" || !visible.length;
  if (!visible.length) {
    return;
  }
  if (state.view === "table") {
    renderTable(visible, comparing);
  } else {
    // Averages look back past the start of the period, so that its first
    // days are averages too.
    const all = weightedAverages(readings, state.average);
    const averages = all.filter((_, index) => inRange(readings[index]));
    const drawing = comparing
      ? compareScene(visible, charts[0].width)
      : scene(visible, averages, range, charts[0].width);
    charts.forEach((chart) => chart.show(drawing, statusLine.textContent));
    byId("average").hidden = drawing.unit !== "reading";
    byId("zoom-hint").hidden = comparing;
  }
}

function renderControls(range, now, first, comparing) {
  for (const button of document.querySelectorAll("[data-range]")) {
    button.ariaPressed = String(button.dataset.range === state.range);
  }
  for (const button of document.querySelectorAll("[data-view]")) {
    button.ariaPressed = String(button.dataset.view === state.view);
  }
  const years = new Set([...yearsOf(state.readings), now.slice(0, 4)]);
  const year = /^\d{4}$/.test(state.range) ? state.range : "";
  if (year) {
    years.add(year);
  }
  byId("year").replaceChildren(
    new Option("–", ""),
    ...[...years].toSorted().toReversed().map((item) => new Option(item, item)),
  );
  byId("year").value = year;

  byId("dates").hidden = comparing;
  byId("from").value = range.from;
  byId("to").value = range.to;
  byId("earlier").disabled = !first || range.from <= first;
  byId("later").disabled = range.to >= now;

  byId("period").value = state.period;
  byId("average").hidden = comparing || state.view === "table";
  byId("average-mode").value = state.average.mode;
  if (document.activeElement !== byId("average-window")) {
    byId("average-window").value = state.average.size;
  }
}

function renderStatus(readings, visible, range, comparing) {
  if (!state.readings.length) {
    setText(statusLine, "No readings yet. Add your first one above, or import a file on the Data page.");
  } else if (!visible.length) {
    setText(statusLine, "No readings in this period.");
  } else if (comparing) {
    const years = yearsOf(visible);
    setText(statusLine, `Monthly averages of ${visible.length} readings, ${years[0]} to ${years.at(-1)}.`);
  } else {
    const [from, to] = [range.from, range.to].map((date) => formatDay(dayNumber(date)));
    setText(statusLine, `${visible.length} of ${readings.length} readings, ${from} to ${to}.`);
  }
}

function setTile(name, value, note = "") {
  const small = document.createElement("small");
  small.textContent = note;
  page.querySelector(`[data-tile="${name}"]`).replaceChildren(value, ...(note ? [small] : []));
}

function renderSummary(visible) {
  byId("summary").hidden = !visible.length;
  if (!visible.length) {
    return;
  }
  const average = (key) => mean(visible.map((reading) => reading[key]));
  const latest = visible.at(-1);
  setTile("count", String(visible.length));
  setTile(
    "pressure",
    `${Math.round(average("systolic"))}/${Math.round(average("diastolic"))}`,
    "mm Hg",
  );
  setTile("pulse", show(Math.round(average("pulse"))), "bpm");
  setTile(
    "latest",
    `${latest.systolic}/${latest.diastolic}, ${latest.pulse}`,
    readingTitle(latest),
  );
}

function renderTable(visible, comparing) {
  const table = comparing ? compareTable(visible) : readingsTable(visible, openEditor);
  byId("table-wrap").replaceChildren(table);
  byId("month-control").hidden = comparing;
  fillMonths(byId("month"), table);
}

// Changing readings.

function keep(reading) {
  const others = state.readings.filter((item) => item.id !== reading.id);
  state.readings = inOrder([...others, prepare(reading)]);
  render();
}

function numbersOf(form) {
  const { systolic, diastolic, pulse } = form.elements;
  return {
    systolic: Number(systolic.value),
    diastolic: Number(diastolic.value),
    pulse: Number(pulse.value),
  };
}

function momentOf(form) {
  const { date, time, period } = form.elements;
  return time.value
    ? { measured_at: `${date.value}T${time.value}` }
    : { date: date.value, period: period.value };
}

// Morning or evening has to be asked only when the time is not known.
function syncPeriodField(form) {
  form.querySelector("[data-period-field]").hidden = Boolean(form.elements.time.value);
}

function describe(reading) {
  return `${reading.systolic}/${reading.diastolic}, pulse ${reading.pulse}, ${readingTitle(prepare(reading))}`;
}

// Runs an action for a form: one at a time, with the outcome shown in it.
async function submit(form, action) {
  const message = form.querySelector("[data-message]");
  const buttons = [...form.querySelectorAll("button")];
  buttons.forEach((button) => (button.disabled = true));
  setText(message, "");
  try {
    setText(message, (await action()) ?? "");
  } catch (error) {
    setText(message, error.message, true);
  } finally {
    buttons.forEach((button) => (button.disabled = false));
  }
}

function syncWhen() {
  const earlier = addForm.elements.when.value === "earlier";
  const fields = addForm.querySelector("[data-earlier]");
  fields.hidden = !earlier;
  fields.disabled = !earlier;
  const now = today(page.dataset.timeZone);
  addForm.elements.date.max = now;
  addForm.elements.date.value ||= now;
}

addForm.addEventListener("change", (event) => {
  if (event.target.name === "when") {
    syncWhen();
  }
});

addForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submit(addForm, async () => {
    const earlier = addForm.elements.when.value === "earlier";
    const saved = await api.add({
      ...numbersOf(addForm),
      ...(earlier ? momentOf(addForm) : {}),
    });
    for (const name of ["systolic", "diastolic", "pulse"]) {
      addForm.elements[name].value = "";
    }
    // "Earlier" stays chosen: catching up usually takes more than one.
    addForm.elements.systolic.focus();
    keep(saved);
    return `Saved ${describe(saved)}.`;
  });
});

function openEditor(reading) {
  state.editing = reading;
  const { elements } = editForm;
  for (const name of ["systolic", "diastolic", "pulse", "date", "period"]) {
    elements[name].value = reading[name];
  }
  elements.time.value = clock(reading) ?? "";
  elements.date.max = today(page.dataset.timeZone);
  syncPeriodField(editForm);
  setText(editForm.querySelector("[data-message]"), "");
  editDialog.showModal();
}

// Without a change of time none is sent, and the server keeps the exact
// second and a label that was chosen by hand.
function movedMoment(reading) {
  const { date, time, period } = editForm.elements;
  const same =
    date.value === reading.date &&
    time.value === (clock(reading) ?? "") &&
    period.value === reading.period;
  return same ? {} : momentOf(editForm);
}

editForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submit(editForm, async () => {
    const { editing } = state;
    keep(await api.replace(editing.id, { ...numbersOf(editForm), ...movedMoment(editing) }));
    editDialog.close();
  });
});

byId("cancel").addEventListener("click", () => editDialog.close());

byId("delete").addEventListener("click", () => {
  submit(editForm, async () => {
    const { editing } = state;
    if (await ask(`Delete ${describe(editing)}?`)) {
      await api.remove(editing.id);
      state.readings = state.readings.filter((item) => item.id !== editing.id);
      editDialog.close();
      render();
    }
  });
});

for (const form of [addForm, editForm]) {
  form.elements.time.addEventListener("input", () => syncPeriodField(form));
}

// Choosing what to show.

for (const button of document.querySelectorAll("[data-range]")) {
  button.addEventListener("click", () => setRange(button.dataset.range));
}
for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => choose({ view: button.dataset.view }));
}
byId("year").addEventListener("change", (event) =>
  setRange(event.target.value || DEFAULT_RANGE),
);
for (const id of ["from", "to"]) {
  byId(id).addEventListener("change", () => {
    const [from, to] = [byId("from").value, byId("to").value];
    if (isValidDate(from) && isValidDate(to) && from <= to) {
      setRange({ from, to });
    } else {
      setText(statusLine, "The first day must not be after the last.", true);
    }
  });
}
for (const [id, direction] of [
  ["earlier", -1],
  ["later", 1],
]) {
  byId(id).addEventListener("click", () => {
    const now = today(page.dataset.timeZone);
    setRange(shiftRange(state.range, direction, now, state.readings[0]?.date));
  });
}
byId("period").addEventListener("change", (event) => choose({ period: event.target.value }));
byId("average-mode").addEventListener("change", (event) =>
  choose({ average: { ...state.average, mode: event.target.value } }),
);
byId("average-window").addEventListener("input", (event) =>
  choose({ average: { ...state.average, size: clampWindow(event.target.value) } }),
);
byId("month").addEventListener("change", (event) => {
  const wrap = byId("table-wrap");
  const row = wrap.querySelector(`[data-month="${event.target.value}"]`);
  // offsetTop of a sticky row is where it is stuck; its body's is not.
  const target = row?.nextElementSibling.offsetTop - row?.offsetHeight * 2;
  wrap.scrollTo({ top: row ? target : 0 });
});

document.addEventListener("themechange", () => charts.forEach((chart) => chart.draw()));
// Width decides how much is condensed, so a new width is a new scene.
let width = 0;
new ResizeObserver(([entry]) => {
  if (Math.round(entry.contentRect.width) !== width) {
    width = Math.round(entry.contentRect.width);
    render();
  }
}).observe(page);

render();
try {
  state.readings = inOrder((await api.list()).map(prepare));
  state.loaded = true;
  render();
} catch (error) {
  setText(statusLine, error.message, true);
}
