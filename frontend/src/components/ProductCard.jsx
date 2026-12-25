import { memo } from "react";
import { Link } from "react-router-dom";
import { CONDITION, money } from "../format";
import { useCompare } from "../hooks";
import Icon from "./Icon";
import Picture from "./Picture";

function ProductCard({ product }) {
  const compare = useCompare();
  const picked = compare.has(product.id);
  const label = picked ? "Remove from compare" : compare.full ? "Compare list is full" : "Add to compare";
  return (
    <article className="card">
      <Link to={`/product/${product.id}`} className="card-link">
        <Picture src={product.image} category={product.category} />
        <h3>{product.name}</h3>
        <p className="card-meta">
          {[CONDITION[product.condition], product.in_stock ? null : "Check stock"].filter(Boolean).join(" · ")}
        </p>
        <p className="price">
          {product.offer_count > 1 && <small>from</small>} {money(product.price)}
          {product.regular_price && <s>{money(product.regular_price)}</s>}
        </p>
        <p className="card-store">
          {product.offer_count > 1 ? `${product.offer_count} offers, best at ${product.best_store}` : product.best_store}
        </p>
      </Link>
      {product.discount >= 5 && <span className="badge">Save {product.discount}%</span>}
      <button
        type="button" className="round pick" aria-pressed={picked} aria-label={`${label}: ${product.name}`}
        title={label} disabled={!picked && compare.full} onClick={() => compare.toggle(product)}
      >
        <Icon name={picked ? "check" : "plus"} size={18} />
      </button>
    </article>
  );
}

export default memo(ProductCard);
