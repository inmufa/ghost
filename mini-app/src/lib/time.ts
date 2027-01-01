export const clock = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });
const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const HOUR = 3_600_000;

const startOfDay = (at: number) => new Date(at).setHours(0, 0, 0, 0);

/** "14:05" today, "Yesterday", or "3 Jan". */
export function shortTime(at: number): string {
  const days = Math.round((startOfDay(Date.now()) - startOfDay(at)) / (24 * HOUR));
  if (days <= 0) return clock.format(at);
  return days === 1 ? "Yesterday" : day.format(at);
}

export function dayOf(at: number): string {
  const text = shortTime(at);
  return text.includes(":") ? "Today" : text;
}

/** "0:42", "12:05" or "1:02:00". */
export function runTime(from: number, now: number): string {
  const all = Math.max(0, Math.floor((now - from) / 1000));
  const [h, m, s] = [Math.floor(all / 3600), Math.floor(all / 60) % 60, all % 60];
  const two = (n: number) => String(n).padStart(2, "0");
  return h ? `${h}:${two(m)}:${two(s)}` : `${m}:${two(s)}`;
}
