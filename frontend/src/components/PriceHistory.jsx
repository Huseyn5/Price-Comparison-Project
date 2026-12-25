import { useState } from "react";
import { money, shortDate } from "../format";

const W = 640, H = 220, PAD = { top: 16, right: 16, bottom: 28, left: 64 };

/** Price over time, one stepped line per store. Colour belongs to the store, not its rank. */
export default function PriceHistory({ offers, now = Date.now() / 1000 }) {
  const [at, setAt] = useState(null);
  const names = [...new Set(offers.map((o) => o.store))].sort();
  const lines = offers
    .filter((o) => o.history.length)
    .slice(0, 6)
    .map((o) => ({ ...o, colour: `var(--series-${(names.indexOf(o.store) % 3) + 1})` }));
  const points = lines.flatMap((l) => l.history);
  if (!lines.some((l) => l.history.length > 1)) {
    return (
      <p className="muted">
        {points.length ? `Tracking since ${shortDate(Math.min(...points.map((p) => p.at)))}. ` : ""}
        The chart appears after the first price change.
      </p>
    );
  }

  const start = Math.min(...points.map((p) => p.at));
  const prices = points.map((p) => p.price);
  const margin = (Math.max(...prices) - Math.min(...prices)) * 0.15 || 1;
  const low = Math.max(0, Math.min(...prices) - margin), high = Math.max(...prices) + margin;
  const x = (t) => PAD.left + ((t - start) / (now - start)) * (W - PAD.left - PAD.right);
  const y = (p) => PAD.top + ((high - p) / (high - low)) * (H - PAD.top - PAD.bottom);
  const priceAt = (line, t) => line.history.filter((h) => h.at <= t).at(-1)?.price;
  const path = ({ history }) =>
    history.map((h, i) => (i ? `H${x(h.at)}V${y(h.price)}` : `M${x(h.at)} ${y(h.price)}`)).join("") + `H${x(now)}`;
  const move = (event) => {
    const box = event.currentTarget.getBoundingClientRect();
    const t = start + (((event.clientX - box.left) / box.width) * W - PAD.left) / (W - PAD.left - PAD.right) * (now - start);
    setAt(Math.min(now, Math.max(start, t)));
  };
  const shown = at ?? now;

  return (
    <figure className="history">
      <figcaption>
        <strong>{at ? shortDate(at) : "Today"}</strong>
        {lines.map((l) => (
          <span key={l.id}>
            <i style={{ background: l.colour }} />
            {l.store} {money(priceAt(l, shown))}
          </span>
        ))}
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Price history by store" onPointerMove={move} onPointerLeave={() => setAt(null)}>
        {[low + margin / 2, (low + high) / 2, high - margin / 2].map((p) => (
          <g key={p}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(p)} y2={y(p)} className="grid-line" />
            <text x={PAD.left - 10} y={y(p) + 4} textAnchor="end">${Math.round(p).toLocaleString("en-CA")}</text>
          </g>
        ))}
        <text x={PAD.left} y={H - 6}>{shortDate(start)}</text>
        <text x={W - PAD.right} y={H - 6} textAnchor="end">Today</text>
        {lines.map((l) => <path key={l.id} d={path(l)} stroke={l.colour} className="history-line" />)}
        {at && <line x1={x(at)} x2={x(at)} y1={PAD.top} y2={H - PAD.bottom} className="crosshair" />}
        {at && lines.map((l) => priceAt(l, at) != null && (
          <circle key={l.id} cx={x(at)} cy={y(priceAt(l, at))} r="5" fill={l.colour} className="dot" />
        ))}
      </svg>
      <details>
        <summary>Show as a table</summary>
        <table>
          <thead><tr><th>Date</th><th>Store</th><th>Price</th></tr></thead>
          <tbody>
            {lines.flatMap((l) => l.history.map((h) => ({ ...h, store: l.store, id: l.id })))
              .sort((a, b) => b.at - a.at)
              .map((h) => (
                <tr key={`${h.id}-${h.at}`}><td>{shortDate(h.at)}</td><td>{h.store}</td><td>{money(h.price)}</td></tr>
              ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
