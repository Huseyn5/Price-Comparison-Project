import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import { get } from "../api";
import Icon from "../components/Icon";
import LiveStatus from "../components/LiveStatus";
import Message from "../components/Message";
import Picture from "../components/Picture";
import PriceHistory from "../components/PriceHistory";
import { ago, CONDITION, money, STOCK } from "../format";
import { useCompare, useLiveCheck } from "../hooks";

export default function Product() {
  const { id } = useParams();
  const compare = useCompare();
  const { data: product, error, refetch } = useQuery({
    queryKey: ["product", id],
    queryFn: ({ signal }) => get(`/products/${id}`, signal),
  });
  const live = useLiveCheck(product ? `/products/${product.id}/refresh` : null, {}, ["product", id]);

  useEffect(() => {
    if (product) document.title = `${product.name} – PriceCompare`;
    return () => { document.title = "PriceCompare"; };
  }, [product]);

  if (error && !product) {
    return error.status === 404 ? (
      <Message title="This product is gone" action={<Link className="button" to="/">Go home</Link>}>No store we follow sells it any more.</Message>
    ) : (
      <Message title="The product didn't load" action={<button type="button" className="button" onClick={() => refetch()}>Try again</button>}>{error.message}</Message>
    );
  }
  if (!product) return <div className="product" aria-busy="true"><div className="card skeleton product-loading" /></div>;

  const best = product.offers[0];
  const picked = compare.has(product.id);
  return (
    <article className="product">
      <div className="product-top">
        <Picture src={product.image_large} category={product.category} alt={product.name} eager />
        <div>
          <p className="muted">
            <Link to={`/search?category=${product.category}`}>{product.category_name}</Link>
            {product.brand && ` · ${product.brand}`}
            {product.model && ` · ${product.model}`}
          </p>
          <h1>{product.name}</h1>
          {CONDITION[product.condition] && <p className="note">{CONDITION[product.condition]}</p>}
          <p className="price price-large">
            {money(best.price)} {best.regular_price && <s>{money(best.regular_price)}</s>}
          </p>
          <p className="muted">at {best.store}. Taxes and shipping not included.</p>
          <div className="actions">
            <a className="button" href={best.url} target="_blank" rel="noopener noreferrer">View at {best.store} <Icon name="out" size={16} /></a>
            <button type="button" className="button quiet" aria-pressed={picked} disabled={!picked && compare.full} onClick={() => compare.toggle(product)}>
              {picked ? "Remove from compare" : compare.full ? "Compare list is full" : "Add to compare"}
            </button>
          </div>
          <LiveStatus {...live} />
        </div>
      </div>

      <section className="panel">
        <h2>{product.offers.length === 1 ? "1 offer" : `${product.offers.length} offers`}</h2>
        <ul className="offers">
          {product.offers.map((o) => (
            <li key={o.id}>
              <a href={o.url} target="_blank" rel="noopener noreferrer">
                <span className="offer-store"><strong>{o.store}</strong><small>{o.name}</small></span>
                <span className={`stock ${o.availability}`}>{STOCK[o.availability]}<small>checked {ago(o.checked_at)}</small></span>
                <span className="price">{money(o.price)}{o.regular_price && <s>{money(o.regular_price)}</s>}</span>
                <Icon name="out" size={18} />
              </a>
            </li>
          ))}
        </ul>
      </section>
      <section className="panel">
        <h2>Price history</h2>
        <PriceHistory offers={product.offers} />
      </section>
    </article>
  );
}
