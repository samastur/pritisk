// Everything that is calculated from readings. Nothing here touches the page.

import { dayNumber, formatMonth, formatWeekday, formatDay, isoDate } from "./dates.js";

export const KEYS = ["systolic", "diastolic", "pulse"];

// Where on its day a reading without an exact time is drawn.
const USUAL_HOUR = { morning: 8, evening: 20 };

// American Heart Association categories for adults.
export const BANDS = {
  systolic: [
    { label: "Normal", key: "normal", max: 120 },
    { label: "Elevated", key: "elevated", min: 120, max: 130 },
    { label: "Stage 1", key: "stage1", min: 130, max: 140 },
    { label: "Stage 2", key: "stage2", min: 140 },
  ],
  diastolic: [
    { label: "Normal", key: "normal", max: 80 },
    { label: "Stage 1", key: "stage1", min: 80, max: 90 },
    { label: "Stage 2", key: "stage2", min: 90 },
  ],
  pulse: [
    { label: "Low", key: "low", max: 60 },
    { label: "Typical", key: "normal", min: 60, max: 101 },
    { label: "High", key: "high", min: 101 },
  ],
};

export function band(key, value) {
  return BANDS[key].find((item) => value < (item.max ?? Infinity));
}

// The worse of the two pressures decides.
export function category(reading) {
  const order = BANDS.systolic.map((item) => item.key);
  return [band("systolic", reading.systolic), band("diastolic", reading.diastolic)].reduce(
    (worst, item) => (order.indexOf(item.key) > order.indexOf(worst.key) ? item : worst),
  );
}

// "07:30", or null when only the day is known. The server sends times in
// the user's time zone, so the digits are the ones to show.
export function clock(reading) {
  return reading.measured_at ? reading.measured_at.slice(11, 16) : null;
}

// Adds the day number and the place on a time axis, in days.
export function prepare(reading) {
  const day = dayNumber(reading.date);
  const time = clock(reading);
  const [hours, minutes] = time
    ? time.split(":").map(Number)
    : [USUAL_HOUR[reading.period], 0];
  return { ...reading, day, x: day + (hours + minutes / 60) / 24 };
}

export function inOrder(readings) {
  return readings.toSorted((a, b) => a.x - b.x || a.id - b.id);
}

export function mean(values) {
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

// A weighted average for each reading, looking back over a number of
// readings or days. The newest counts most and the weight falls evenly.
export function weightedAverages(readings, { size, mode }) {
  return readings.map((reading, index) => {
    const totals = { systolic: 0, diastolic: 0, pulse: 0 };
    let weights = 0;
    for (let i = index; i >= 0; i -= 1) {
      const age = mode === "days" ? reading.day - readings[i].day : index - i;
      if (age >= size) {
        break;
      }
      weights += size - age;
      for (const key of KEYS) {
        totals[key] += readings[i][key] * (size - age);
      }
    }
    return Object.fromEntries(KEYS.map((key) => [key, totals[key] / weights]));
  });
}

// How finely readings can be drawn in a number of pixels.
export function chooseUnit(count, days, width) {
  if (count * 2.5 <= width) {
    return "reading";
  }
  return (days / 7) * 4 <= width ? "week" : "month";
}

const UNITS = {
  // Weeks begin on Monday; 1 January 1970 was a Thursday.
  week: {
    key: (reading) => Math.floor((reading.day + 3) / 7),
    title: (reading) =>
      `Week of ${formatDay(Math.floor((reading.day + 3) / 7) * 7 - 3)}`,
  },
  month: {
    key: (reading) => reading.date.slice(0, 7),
    title: (reading) => formatMonth(reading.day),
  },
};

function summarise(readings) {
  const values = (key) => readings.map((reading) => reading[key]);
  return Object.fromEntries(
    KEYS.map((key) => [
      key,
      {
        mean: mean(values(key)),
        low: Math.min(...values(key)),
        high: Math.max(...values(key)),
      },
    ]),
  );
}

// Condenses readings into weeks or months.
export function condense(readings, unit) {
  const { key, title } = UNITS[unit];
  return [...Map.groupBy(readings, key).values()].map((group) => ({
    x: mean(group.map((reading) => reading.x)),
    title: title(group[0]),
    count: group.length,
    ...summarise(group),
  }));
}

// Monthly averages, year by year: [{ year, months: [{…} or null × 12] }].
export function byYear(readings) {
  const years = Map.groupBy(readings, (reading) => reading.date.slice(0, 4));
  return [...years].map(([year, group]) => {
    const months = Map.groupBy(group, (reading) => Number(reading.date.slice(5, 7)) - 1);
    return {
      year,
      months: Array.from({ length: 12 }, (_, month) =>
        months.has(month)
          ? { count: months.get(month).length, ...summarise(months.get(month)) }
          : null,
      ),
    };
  });
}

export function readingTitle(reading) {
  return `${formatWeekday(reading.day)}, ${clock(reading) ?? reading.period}`;
}

export function yearsOf(readings) {
  return [...new Set(readings.map((reading) => reading.date.slice(0, 4)))].toSorted();
}

export function monthStart(reading) {
  return dayNumber(`${isoDate(reading.day).slice(0, 7)}-01`);
}
