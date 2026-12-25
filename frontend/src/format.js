const dollars = new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" });
const relative = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
const day = new Intl.DateTimeFormat("en-CA", { month: "short", day: "numeric" });

export const money = (value) => (value == null ? "–" : dollars.format(value));
export const shortDate = (seconds) => day.format(seconds * 1000);

export function ago(seconds, now = Date.now() / 1000) {
  const past = now - seconds;
  if (past < 60) return "just now";
  if (past < 3600) return relative.format(-Math.floor(past / 60), "minute");
  if (past < 86400) return relative.format(-Math.floor(past / 3600), "hour");
  return relative.format(-Math.floor(past / 86400), "day");
}

export const STOCK = { in_stock: "In stock", out_of_stock: "Out of stock", unknown: "Check store" };
export const CONDITION = { refurbished: "Refurbished", used: "Used / open box" };
