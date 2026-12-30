// The same data as the charts, as tables.

import { dayNumber, formatDayInMonth, formatDayInYear, formatMonth, formatMonthName, formatWeekday } from "./dates.js";
import { show } from "./charts.js";
import { KEYS, band, byYear, category, clock, monthStart } from "./stats.js";

function element(name, { text, ...properties } = {}, children = []) {
  const node = Object.assign(document.createElement(name), properties);
  if (text !== undefined) {
    node.textContent = text;
  }
  node.append(...children);
  return node;
}

// A name and a shorter one for phones; a screen reader hears only the first.
function shortened(text, short) {
  const spare = element("span", { text: short, className: "short-name" });
  spare.setAttribute("aria-hidden", "true");
  return [element("span", { text, className: "long-name" }), spare];
}

function headings(names) {
  return element("thead", {}, [
    element(
      "tr",
      {},
      names.map(({ text, short, className = "" }) =>
        element("th", { className, scope: "col" }, short ? shortened(text, short) : [text]),
      ),
    ),
  ]);
}

function readingRow(reading, onEdit) {
  const worst = category(reading);
  const time = clock(reading) ?? (reading.period === "morning" ? "Morning" : "Evening");
  const edit = element("button", { className: "button", type: "button", text: "Edit" });
  edit.setAttribute("aria-label", `Edit ${formatWeekday(reading.day)}, ${time}`);
  edit.addEventListener("click", () => onEdit(reading));
  return element("tr", {}, [
    element("td", {}, shortened(formatDayInYear(reading.day), formatDayInMonth(reading.day))),
    element("td", { text: time }),
    ...KEYS.map((key) => {
      const { key: name } = band(key, reading[key]);
      return element("td", {
        text: String(reading[key]),
        className: name === "normal" ? "" : `band-${name}`,
      });
    }),
    element("td", {
      text: worst.label,
      className: `category category-column ${worst.key}`,
    }),
    element("td", {}, [edit]),
  ]);
}

// Newest first, with a heading for each month to jump to.
export function readingsTable(readings, onEdit) {
  const body = element("tbody");
  let month = null;
  for (const reading of readings.toReversed()) {
    if (monthStart(reading) !== month) {
      month = monthStart(reading);
      const heading = element("th", { text: formatMonth(month), colSpan: 7 });
      heading.scope = "rowgroup";
      const row = element("tr", { className: "month-row" }, [heading]);
      row.dataset.month = reading.date.slice(0, 7);
      body.append(row);
    }
    body.append(readingRow(reading, onEdit));
  }
  return element("table", { className: "readings-table" }, [
    headings([
      { text: "Date" },
      { text: "Time" },
      { text: "Systolic", short: "Sys" },
      { text: "Diastolic", short: "Dia" },
      { text: "Pulse" },
      { text: "Category", className: "category-column" },
      { text: "" },
    ]),
    body,
  ]);
}

// Months down, years across: average pressure, then pulse.
export function compareTable(readings) {
  const years = byYear(readings).toReversed();
  const rows = Array.from({ length: 12 }, (_, month) => {
    const name = formatMonthName(dayNumber("2000-01-15") + month * 30.4);
    return element("tr", {}, [
      element("th", { text: name, scope: "row" }),
      ...years.map(({ months }) => {
        const value = months[month];
        const text = value
          ? `${Math.round(value.systolic.mean)}/${Math.round(value.diastolic.mean)}, ${Math.round(value.pulse.mean)}`
          : "–";
        const title = value
          ? KEYS.map((key) => show(value[key].mean)).join(", ")
          : "No readings";
        return element("td", { text, title });
      }),
    ]);
  });
  return element("table", { className: "compare-table" }, [
    headings([{ text: "Average pressure, pulse" }, ...years.map(({ year }) => ({ text: year }))]),
    element("tbody", {}, rows),
  ]);
}

// Fills the "Jump to" menu with the months in a table, grouped by year.
export function fillMonths(select, table) {
  const months = [...table.querySelectorAll("[data-month]")].map((row) => row.dataset.month);
  const years = Map.groupBy(months, (month) => month.slice(0, 4));
  select.replaceChildren(
    new Option("Month", ""),
    ...[...years].map(([year, items]) => {
      const group = element("optgroup", { label: year });
      group.append(
        ...items.map((month) => new Option(formatMonth(dayNumber(`${month}-01`)), month)),
      );
      return group;
    }),
  );
}
