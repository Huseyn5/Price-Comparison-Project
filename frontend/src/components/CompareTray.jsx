import { Link, useLocation } from "react-router-dom";
import { useCompare } from "../hooks";
import Icon from "./Icon";
import Picture from "./Picture";

export default function CompareTray() {
  const { items, toggle, clear } = useCompare();
  const { pathname } = useLocation();
  if (!items.length || pathname === "/compare") return null;
  return (
    <aside className="tray glass" aria-label="Products to compare">
      <ul>
        {items.map((p) => (
          <li key={p.id}>
            <button type="button" onClick={() => toggle(p)} aria-label={`Remove ${p.name}`} title={p.name}>
              <Picture src={p.image} category={p.category} />
              <span className="tray-x"><Icon name="close" size={12} /></span>
            </button>
          </li>
        ))}
      </ul>
      <button type="button" className="link" onClick={clear}>Clear</button>
      {items.length > 1 ? (
        <Link className="button" to={`/compare?ids=${items.map((p) => p.id).join(",")}`}>Compare {items.length}</Link>
      ) : (
        <span className="tray-hint">Add one more</span>
      )}
    </aside>
  );
}
