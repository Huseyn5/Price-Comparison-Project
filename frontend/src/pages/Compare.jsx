import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { get } from "../api";
import Message from "../components/Message";
import Picture from "../components/Picture";
import { CONDITION, money } from "../format";
import { useCompare } from "../hooks";

export default function Compare() {
  const [params, setParams] = useSearchParams();
  const { has, toggle } = useCompare();
  const ids = params.get("ids") || "";
  const { data, error } = useQuery({
    queryKey: ["compare", ids],
    queryFn: ({ signal }) => get(`/compare?ids=${encodeURIComponent(ids)}`, signal),
    enabled: Boolean(ids),
    placeholderData: keepPreviousData,
  });
  const items = ids ? data?.items : [];
  if (error) return <Message title="The comparison didn't load">{error.message}</Message>;
  if (!items) return <div className="card skeleton product-loading" aria-busy="true" />;
  if (!items.length) {
    return <Message title="Nothing to compare" action={<Link className="button" to="/search">Browse products</Link>}>Use the plus button on a product to add it.</Message>;
  }

  const cheapest = Math.min(...items.map((p) => p.price));
  const stores = [...new Set(items.flatMap((p) => p.offers.map((o) => o.store)))].sort();
  const remove = (product) => {
    if (has(product.id)) toggle(product);
    setParams({ ids: items.filter((p) => p.id !== product.id).map((p) => p.id).join(",") }, { replace: true });
  };
  const row = (label, cell) => (
    <tr key={label}><th scope="row">{label}</th>{items.map((p) => <td key={p.id}>{cell(p) || "–"}</td>)}</tr>
  );
  return (
    <>
      <h1 className="page-title">Compare</h1>
      <div className="panel compare" tabIndex="0" role="group" aria-label="Comparison table">
        <table>
          <thead>
            <tr>
              <td />
              {items.map((p) => (
                <th key={p.id} scope="col">
                  <Link to={`/product/${p.id}`}><Picture src={p.image} category={p.category} />{p.name}</Link>
                  <button type="button" className="link" onClick={() => remove(p)} aria-label={`Remove ${p.name}`}>Remove</button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {row("Best price", (p) => (
              <span className="price">{money(p.price)}{items.length > 1 && p.price === cheapest && <small className="good"> Lowest</small>}</span>
            ))}
            {stores.map((store) => row(store, (p) => {
              const offer = p.offers.find((o) => o.store === store);
              return offer && <a href={offer.url} target="_blank" rel="noopener noreferrer">{money(offer.price)}</a>;
            }))}
            {row("Regular price", (p) => p.regular_price && money(p.regular_price))}
            {row("Brand", (p) => p.brand)}
            {row("Model", (p) => p.model)}
            {row("Condition", (p) => CONDITION[p.condition] || "New")}
            {row("Availability", (p) => (p.in_stock ? "In stock" : "Check store"))}
          </tbody>
        </table>
      </div>
    </>
  );
}
