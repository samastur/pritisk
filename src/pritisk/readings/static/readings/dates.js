// Calendar days, periods and how they are written.
//
// A reading's date is a calendar day, not an instant. Days are therefore
// kept as numbers counted in UTC, where every day has 24 hours; in local
// time, the night the clocks change would make a day go missing.

const DAY_MS = 24 * 60 * 60 * 1000;
const LOCALE = "en-GB";

// "2027-01-05" to the number of days since 1970, and back.
export function dayNumber(iso) {
  return Date.parse(`${iso}T00:00:00Z`) / DAY_MS;
}

export function isoDate(day) {
  return new Date(day * DAY_MS).toISOString().slice(0, 10);
}

export function isValidDate(iso) {
  return /^\d{4}-\d{2}-\d{2}$/.test(iso ?? "") && Number.isFinite(dayNumber(iso));
}

// Today where the user lives, which need not be where the browser is.
export function today(timeZone) {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const part = (type) => parts.find((item) => item.type === type).value;
  return `${part("year")}-${part("month")}-${part("day")}`;
}

function formatter(options) {
  const format = new Intl.DateTimeFormat(LOCALE, { timeZone: "UTC", ...options });
  return (day) => format.format(day * DAY_MS);
}

export const formatDay = formatter({ day: "numeric", month: "short", year: "numeric" });
export const formatWeekday = formatter({
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
});
// For places where the rest of the date is given nearby.
export const formatDayInYear = formatter({ weekday: "short", day: "numeric", month: "short" });
export const formatDayInMonth = formatter({ weekday: "short", day: "numeric" });
export const formatMonth = formatter({ month: "long", year: "numeric" });
export const formatMonthName = formatter({ month: "long" });
const formatShortDay = formatter({ day: "numeric", month: "short" });
const formatShortMonth = formatter({ month: "short" });

// The same day some months away; 31 January plus a month is 28 February.
export function addMonths(iso, months) {
  const [year, month, day] = iso.split("-").map(Number);
  const lastOfTarget = new Date(Date.UTC(year, month + months, 0));
  const target = Math.min(day, lastOfTarget.getUTCDate());
  return isoDate(lastOfTarget.getTime() / DAY_MS - lastOfTarget.getUTCDate() + target);
}

// What a period such as "90d", "1y", "2026" or "all" covers, as the first
// and last day. An explicit { from, to } is returned as it is.
export function resolveRange(range, todayIso, firstIso) {
  if (typeof range === "object") {
    return range;
  }
  if (/^\d{4}$/.test(range)) {
    return { from: `${range}-01-01`, to: `${range}-12-31` };
  }
  if (range === "all" || range === "compare") {
    return { from: firstIso ?? todayIso, to: todayIso };
  }
  if (range === "1y") {
    return { from: isoDate(dayNumber(addMonths(todayIso, -12)) + 1), to: todayIso };
  }
  const days = Number.parseInt(range, 10);
  return { from: isoDate(dayNumber(todayIso) - days + 1), to: todayIso };
}

// The period of the same length just before or after. direction is -1 or 1.
export function shiftRange(range, direction, todayIso, firstIso) {
  if (typeof range === "string" && /^\d{4}$/.test(range)) {
    return String(Number(range) + direction);
  }
  const { from, to } = resolveRange(range, todayIso, firstIso);
  const length = dayNumber(to) - dayNumber(from) + 1;
  return {
    from: isoDate(dayNumber(from) + direction * length),
    to: isoDate(dayNumber(to) + direction * length),
  };
}

function monthTicks(first, last, step) {
  const ticks = [];
  const [year, month] = isoDate(first).split("-").map(Number);
  // Start from January, so that ticks fall on the same months every year.
  for (let index = 0; ; index += step) {
    const day = Date.UTC(year, index, 1) / DAY_MS;
    if (day > last) {
      return ticks;
    }
    if (index >= month - 1 && day >= first) {
      ticks.push(day);
    }
  }
}

function dayTicks(first, last, step) {
  const ticks = [];
  for (let day = first; day <= last; day += step) {
    ticks.push(day);
  }
  return ticks;
}

// Labelled places on a time axis from day to day, as many as fit.
export function timeTicks(first, last, width) {
  const room = Math.max(2, Math.floor(width / 56));
  for (const step of [1, 2, 7, 14]) {
    if ((last - first) / step < room) {
      return dayTicks(first, last, step).map((day) => ({
        day,
        label: formatShortDay(day),
      }));
    }
  }
  for (const step of [1, 2, 3, 6, 12, 24, 60, 120]) {
    if ((last - first) / 30.4 / step < room) {
      return monthTicks(first, last, step).map((day, index) => {
        const iso = isoDate(day);
        const january = iso.slice(5, 7) === "01";
        if (step >= 12) {
          return { day, label: iso.slice(0, 4) };
        }
        const name = formatShortMonth(day);
        return { day, label: january || index === 0 ? `${name} ${iso.slice(0, 4)}` : name };
      });
    }
  }
  return [];
}
