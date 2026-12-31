// Draws the three charts and answers the pointer and the arrow keys.
//
// A "scene" says what to draw and is made by scene() or compareScene(). All
// three charts show the same scene, each its own number from it.

import { dayNumber, formatDay, formatMonthName, isoDate, timeTicks } from "./dates.js";
import { BANDS, KEYS, byYear, chooseUnit, condense, readingTitle } from "./stats.js";

const NAMES = { systolic: "Systolic", diastolic: "Diastolic", pulse: "Pulse" };
const UNITS = { systolic: "mm Hg", diastolic: "mm Hg", pulse: "bpm" };
const PADDING = { left: 44, right: 14, top: 24, bottom: 34 };
const YEAR_COLOURS = 8;
// A line across a longer silence, in days, would invent readings.
const LONGEST_GAP = { reading: 30, week: 45, month: 100 };
// In pixels. Anything shorter is a click by an unsteady hand.
const SHORTEST_DRAG = 6;

const number = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 1 });
export const show = (value) => number.format(value);

// Readings between two days: each one, or condensed if there are too many.
export function scene(readings, averages, { from, to }, width) {
  const first = dayNumber(from);
  const last = dayNumber(to) + 1;
  const plotWidth = width - PADDING.left - PADDING.right;
  const unit = chooseUnit(readings.length, last - first, plotWidth);
  const shared = {
    unit,
    first,
    last,
    zoomable: true,
    ticks: timeTicks(first, last - 1, plotWidth),
  };

  if (unit === "reading") {
    const series = (values) => (key) =>
      readings.map((reading, index) => ({ x: reading.x, y: values(index)[key] }));
    return {
      ...shared,
      legend: [
        { label: "Readings", colour: "--raw" },
        { label: "Weighted average", colour: "--avg" },
      ],
      lines: [
        { colour: "--raw", width: 1.2, faint: true, dots: true, points: series((i) => readings[i]) },
        { colour: "--avg", width: 2.5, points: series((i) => averages[i]) },
      ],
      stops: readings.map((reading, index) => ({
        x: reading.x,
        title: readingTitle(reading),
        head: ["Reading", "Average"],
        rows: () => KEYS.map((key) => [NAMES[key], show(reading[key]), show(averages[index][key])]),
      })),
    };
  }

  const groups = condense(readings, unit);
  return {
    ...shared,
    legend: [
      { label: unit === "week" ? "Weekly average" : "Monthly average", colour: "--avg" },
      { label: "Lowest to highest", colour: "--raw", kind: "range" },
    ],
    ranges: (key) => groups.map((group) => ({ x: group.x, ...group[key] })),
    lines: [
      {
        colour: "--avg",
        width: 2.5,
        points: (key) => groups.map((group) => ({ x: group.x, y: group[key].mean })),
      },
    ],
    stops: groups.map((group) => ({
      x: group.x,
      title: `${group.title} (${group.count})`,
      head: ["Average", "Range"],
      rows: () =>
        KEYS.map((key) => [
          NAMES[key],
          show(group[key].mean),
          `${group[key].low}–${group[key].high}`,
        ]),
    })),
  };
}

export function yearColour(year) {
  // Tied to the year itself, so that it survives any change of filter.
  return `--year-${Number(year) % YEAR_COLOURS}`;
}

// One line of monthly averages for each of the latest years.
export function compareScene(readings, width) {
  const years = byYear(readings).slice(-YEAR_COLOURS);
  const months = Array.from({ length: 12 }, (_, month) => month);
  const monthName = (month) => formatMonthName(dayNumber("2000-01-15") + month * 30.4);
  // "Jan", or just "J" where twelve longer names would run together.
  const letters = width / 12 < 32 ? 1 : 3;
  return {
    unit: "calendar",
    first: 0,
    last: 12,
    ticks: months.map((month) => ({ day: month + 0.5, label: monthName(month).slice(0, letters) })),
    legend: years.map(({ year }) => ({ label: year, colour: yearColour(year) })),
    lines: years.map(({ year, months: values }, index) => ({
      colour: yearColour(year),
      width: index === years.length - 1 ? 3 : 1.8,
      dots: true,
      points: (key) =>
        values.flatMap((value, month) =>
          value ? [{ x: month + 0.5, y: value[key].mean }] : [],
        ),
    })),
    stops: months.map((month) => ({
      x: month + 0.5,
      title: monthName(month),
      head: ["Average", "Readings"],
      rows: (key) =>
        years
          .filter(({ months: values }) => values[month])
          .toReversed()
          .map(({ year, months: values }) => [
            year,
            show(values[month][key].mean),
            String(values[month].count),
            yearColour(year),
          ]),
    })),
  };
}

function colour(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function niceStep(span) {
  const rough = span / 5;
  const power = 10 ** Math.floor(Math.log10(rough));
  return [1, 2, 5, 10].find((factor) => factor * power >= rough) * power;
}

// The band limits are always in view, so that the bands can be compared
// between periods.
function yScale(values, bands) {
  const limits = bands.flatMap((item) => [item.min, item.max]).filter(Number.isFinite);
  const low = Math.min(...values, ...limits);
  const high = Math.max(...values, ...limits);
  const padding = Math.max(5, (high - low) * 0.1);
  const step = niceStep(high - low + 2 * padding);
  return {
    min: Math.max(0, Math.floor((low - padding) / step) * step),
    max: Math.ceil((high + padding) / step) * step,
    step,
  };
}

function legendItem({ label, colour: name, kind = "" }) {
  const item = document.createElement("span");
  item.className = "legend-item";
  const swatch = document.createElement("span");
  swatch.className = `swatch ${kind}`;
  swatch.style.background = `var(${name})`;
  item.append(swatch, label);
  return item;
}

function bandLabel({ label, min, max }, key) {
  // Pulse is whole numbers and "typical" includes 100.
  const top = key === "pulse" && max === 101 ? 100 : max - 1;
  if (min === undefined) {
    return `${label} <${max}`;
  }
  return max === undefined ? `${label} ≥${min}` : `${label} ${min}–${top}`;
}

export class Chart {
  // onSelect gets the { from, to } that was dragged across.
  constructor(card, onSelect) {
    this.key = card.dataset.chart;
    this.canvas = card.querySelector("canvas");
    this.tooltip = card.querySelector(".chart-tooltip");
    this.seriesLegend = card.querySelector("[data-series-legend]");
    this.onSelect = onSelect;
    this.scene = null;
    this.active = -1;
    this.drag = null;

    card.querySelector("[data-band-legend]").append(
      ...BANDS[this.key].map((item) =>
        legendItem({ label: bandLabel(item, this.key), colour: `--${item.key}`, kind: "band" }),
      ),
    );
    this.canvas.addEventListener("pointermove", (event) => this.move(event));
    this.canvas.addEventListener("pointerdown", (event) => this.press(event));
    this.canvas.addEventListener("pointerup", () => this.release());
    this.canvas.addEventListener("pointerleave", () => this.activate(-1));
    this.canvas.addEventListener("pointercancel", () => this.cancel());
    this.canvas.addEventListener("blur", () => this.activate(-1));
    this.canvas.addEventListener("keydown", (event) => this.step(event));
  }

  get width() {
    return this.canvas.clientWidth;
  }

  show(newScene, summary) {
    this.scene = newScene;
    this.active = -1;
    this.drag = null;
    this.canvas.classList.toggle("zoomable", Boolean(newScene.zoomable));
    this.seriesLegend.replaceChildren(...newScene.legend.map(legendItem));
    this.canvas.setAttribute("aria-label", `${NAMES[this.key]}. ${summary}`);
    this.draw();
  }

  position(event) {
    return event.clientX - this.canvas.getBoundingClientRect().left;
  }

  press(event) {
    this.point(event);
    // A finger dragged sideways reads values.
    if (this.scene?.zoomable && event.pointerType !== "touch" && event.button === 0) {
      const x = this.position(event);
      this.drag = { start: x, end: x };
      // Keeps the drag going outside the canvas.
      this.canvas.setPointerCapture(event.pointerId);
    }
  }

  move(event) {
    if (this.drag) {
      this.drag.end = this.position(event);
      this.draw();
    } else {
      this.point(event);
    }
  }

  release() {
    const { selection } = this;
    this.drag = null;
    if (selection) {
      this.onSelect({ from: isoDate(selection.first), to: isoDate(selection.last) });
    }
  }

  cancel() {
    this.drag = null;
    this.active = -1;
    this.draw();
  }

  // The first and last day dragged across, or null.
  get selection() {
    if (!this.drag || Math.abs(this.drag.end - this.drag.start) < SHORTEST_DRAG) {
      return null;
    }
    const [first, last] = [this.drag.start, this.drag.end]
      .toSorted((a, b) => a - b)
      .map((x) => this.day(x));
    return { first, last };
  }

  // The day drawn at a place, or the nearest one there is.
  day(x) {
    const { first, last } = this.scene;
    const width = this.width - PADDING.left - PADDING.right;
    const day = Math.floor(first + ((x - PADDING.left) / width) * (last - first));
    return Math.min(last - 1, Math.max(first, day));
  }

  point(event) {
    const x = this.position(event);
    const stops = this.scene?.stops ?? [];
    let nearest = -1;
    stops.forEach((stop, index) => {
      if (
        nearest < 0 ||
        Math.abs(this.x(stop.x) - x) < Math.abs(this.x(stops[nearest].x) - x)
      ) {
        nearest = index;
      }
    });
    this.activate(nearest);
  }

  step(event) {
    if (event.key === "Escape" && this.drag) {
      event.preventDefault();
      this.cancel();
      return;
    }
    const count = this.scene?.stops.length ?? 0;
    const last = count - 1;
    const target = {
      ArrowLeft: this.active < 0 ? last : Math.max(0, this.active - 1),
      ArrowRight: this.active < 0 ? 0 : Math.min(last, this.active + 1),
      Home: 0,
      End: last,
      Escape: -1,
    }[event.key];
    if (target !== undefined && count) {
      event.preventDefault();
      this.activate(target);
    }
  }

  activate(index) {
    if (index !== this.active) {
      this.active = index;
      this.draw();
    }
  }

  x(value) {
    const { first, last } = this.scene;
    const width = this.width - PADDING.left - PADDING.right;
    return PADDING.left + ((value - first) / (last - first)) * width;
  }

  y(value) {
    const { min, max } = this.scale;
    const height = this.canvas.clientHeight - PADDING.top - PADDING.bottom;
    return PADDING.top + (1 - (value - min) / (max - min)) * height;
  }

  draw() {
    const { canvas, scene: current } = this;
    if (!current || !this.width) {
      return;
    }
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(this.width * ratio);
    canvas.height = Math.round(canvas.clientHeight * ratio);
    this.context = canvas.getContext("2d");
    this.context.setTransform(ratio, 0, 0, ratio, 0, 0);
    this.context.font = "12px system-ui, sans-serif";

    const lines = current.lines.map((line) => ({ ...line, points: line.points(this.key) }));
    const ranges = current.ranges?.(this.key) ?? [];
    this.scale = yScale(
      [
        ...lines.flatMap((line) => line.points.map((point) => point.y)),
        ...ranges.flatMap((range) => [range.low, range.high]),
      ],
      BANDS[this.key],
    );
    this.drawBackground();
    this.drawRanges(ranges);
    lines.forEach((line) => this.drawLine(line));
    if (this.selection) {
      this.drawSelection(this.selection);
    } else {
      this.drawActive(lines);
    }
  }

  drawBackground() {
    const { context, scale, scene: current } = this;
    const right = this.width - PADDING.right;
    const bottom = this.y(scale.min);

    for (const item of BANDS[this.key]) {
      const top = this.y(Math.min(item.max ?? scale.max, scale.max));
      const base = this.y(Math.max(item.min ?? scale.min, scale.min));
      context.fillStyle = colour(`--${item.key}`);
      context.fillRect(PADDING.left, top, right - PADDING.left, base - top);
    }

    context.strokeStyle = colour("--line");
    context.fillStyle = colour("--muted");
    context.lineWidth = 1;
    context.textAlign = "right";
    context.textBaseline = "middle";
    for (let value = scale.min; value <= scale.max; value += scale.step) {
      this.stroke([PADDING.left, this.y(value)], [right, this.y(value)]);
      context.fillText(String(value), PADDING.left - 8, this.y(value));
    }

    context.textBaseline = "top";
    for (const { day, label } of current.ticks) {
      const x = this.x(day);
      this.stroke([x, bottom], [x, bottom + 5]);
      // Keep the outermost labels inside the picture.
      const half = context.measureText(label).width / 2;
      context.textAlign = "center";
      context.fillText(label, Math.min(Math.max(x, half), this.width - half), bottom + 10);
    }

    context.textAlign = "left";
    context.textBaseline = "bottom";
    context.fillText(UNITS[this.key], PADDING.left, PADDING.top - 6);
  }

  stroke(from, to) {
    this.context.beginPath();
    this.context.moveTo(...from);
    this.context.lineTo(...to);
    this.context.stroke();
  }

  drawRanges(ranges) {
    const { context } = this;
    context.save();
    context.strokeStyle = colour("--raw");
    context.globalAlpha = 0.35;
    context.lineCap = "round";
    context.lineWidth = Math.min(6, Math.max(2, (this.width / ranges.length) * 0.4));
    for (const { x, low, high } of ranges) {
      this.stroke([this.x(x), this.y(low)], [this.x(x), this.y(high)]);
    }
    context.restore();
  }

  drawLine({ points, colour: name, width, faint, dots }) {
    const { context } = this;
    const longestGap = LONGEST_GAP[this.scene.unit] ?? 1;
    context.save();
    context.strokeStyle = colour(name);
    context.fillStyle = colour(name);
    context.lineWidth = width;
    context.lineJoin = "round";
    context.lineCap = "round";
    context.globalAlpha = faint ? 0.45 : 1;
    context.beginPath();
    points.forEach(({ x, y }, index) => {
      const jump = index === 0 || x - points[index - 1].x > longestGap;
      context[jump ? "moveTo" : "lineTo"](this.x(x), this.y(y));
    });
    context.stroke();
    context.globalAlpha = 1;
    // A lone point has no line to show it.
    if (dots || points.length === 1) {
      const radius = points.length * 7 > this.width ? 1.6 : 2.6;
      points.forEach(({ x, y }) => this.dot(x, y, radius));
    }
    context.restore();
  }

  dot(x, y, radius) {
    this.context.beginPath();
    this.context.arc(this.x(x), this.y(y), radius, 0, Math.PI * 2);
    this.context.fill();
  }

  // Whole days, just as they will be zoomed in on.
  drawSelection({ first, last }) {
    const { context } = this;
    const [left, right] = [this.x(first), this.x(last + 1)];
    const bottom = this.y(this.scale.min);
    context.save();
    context.fillStyle = colour("--accent");
    context.globalAlpha = 0.25;
    context.fillRect(left, PADDING.top, right - left, bottom - PADDING.top);
    context.globalAlpha = 1;
    context.strokeStyle = colour("--accent-strong");
    context.lineWidth = 1;
    this.stroke([left, PADDING.top], [left, bottom]);
    this.stroke([right, PADDING.top], [right, bottom]);
    context.restore();
    this.tooltip.hidden = false;
    this.tooltip.replaceChildren(this.tooltipTitle(`${formatDay(first)} to ${formatDay(last)}`));
    this.placeTooltip(this.drag.end < this.drag.start ? left : right);
  }

  drawActive(lines) {
    const stop = this.scene.stops[this.active];
    const rows = stop?.rows(this.key) ?? [];
    this.tooltip.hidden = !rows.length;
    if (!rows.length) {
      return;
    }
    const { context } = this;
    context.strokeStyle = colour("--accent-strong");
    context.lineWidth = 1;
    this.stroke(
      [this.x(stop.x), PADDING.top],
      [this.x(stop.x), this.y(this.scale.min)],
    );
    for (const line of lines) {
      const point = line.points.find((item) => item.x === stop.x);
      if (point) {
        context.fillStyle = colour("--panel");
        this.dot(point.x, point.y, 6.5);
        context.fillStyle = colour(line.colour);
        this.dot(point.x, point.y, 4.5);
      }
    }
    this.fillTooltip(stop, rows);
    this.placeTooltip(this.x(stop.x));
  }

  tooltipTitle(text) {
    const title = document.createElement("p");
    title.className = "tooltip-title";
    title.textContent = text;
    return title;
  }

  fillTooltip(stop, rows) {
    const title = this.tooltipTitle(stop.title);
    const grid = document.createElement("div");
    grid.className = "tooltip-grid";
    const cell = (text, className = "") => {
      const element = document.createElement("span");
      element.className = className;
      element.textContent = text;
      return element;
    };
    grid.append(cell("", "head"), ...stop.head.map((text) => cell(text, "head")));
    for (const [label, value, extra, keyColour] of rows) {
      const name = cell(label);
      if (keyColour) {
        const key = cell("", "key");
        key.style.background = `var(${keyColour})`;
        name.prepend(key);
      }
      grid.append(name, cell(value), cell(extra));
    }
    this.tooltip.replaceChildren(title, grid);
  }

  // Beside the crosshair, on the side with more room, so that neither the
  // tooltip nor a finger covers the point.
  placeTooltip(x) {
    const { tooltip, canvas } = this;
    const room = canvas.offsetLeft + canvas.offsetWidth;
    const left = canvas.offsetLeft + x;
    const wanted = x > this.width / 2 ? left - tooltip.offsetWidth - 14 : left + 14;
    tooltip.style.left = `${Math.max(8, Math.min(wanted, room - tooltip.offsetWidth))}px`;
    tooltip.style.top = `${canvas.offsetTop + PADDING.top + 4}px`;
  }
}
