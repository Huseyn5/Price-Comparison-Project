import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { get } from "../api";
import Icon from "../components/Icon";
import Message from "../components/Message";
import Picture from "../components/Picture";
import ProductCard from "../components/ProductCard";

function Shelf({ title, items, more }) {
  if (!items.length) return null;
  return (
    <section className="shelf">
      <div className="shelf-head">
        <h2>{title}</h2>
        <Link to={more}>See all <Icon name="chevron" size={14} /></Link>
      </div>
      <div className="shelf-row" tabIndex="0" role="group" aria-label={title}>
        {items.map((p) => <ProductCard key={p.id} product={p} />)}
      </div>
    </section>
  );
}

export default function Home() {
  const { data, error, refetch } = useQuery({ queryKey: ["home"], queryFn: ({ signal }) => get("/home", signal) });
  if (error) {
    return <Message title="Products didn't load" action={<button type="button" className="button" onClick={() => refetch()}>Try again</button>}>{error.message}</Message>;
  }
  if (data && !data.recent.length && !data.categories.length) {
    return <Message title="No products yet">Start the scraper with <code>python worker.py</code>. Products appear here as it finds them.</Message>;
  }
  return (
    <>
      <h1 className="headline">One product. Every store’s price.</h1>
      {data ? (
        <>
          <nav className="tiles" aria-label="Categories">
            {data.categories.map((c) => (
              <Link key={c.slug} to={`/search?category=${c.slug}`} className="tile">
                <Picture src={c.image} category={c.slug} eager />
                <strong>{c.name}</strong>
                <span>{c.count}</span>
              </Link>
            ))}
          </nav>
          <Shelf title="Compare across stores" items={data.compare} more="/search?compare=1" />
          <Shelf title="Biggest discounts" items={data.deals} more="/search?sort=discount&in_stock=1" />
          <Shelf title="Recently checked" items={data.recent} more="/search?sort=newest" />
        </>
      ) : (
        <div className="grid" aria-busy="true" aria-label="Loading">
          {Array.from({ length: 8 }, (_, i) => <div key={i} className="card skeleton" />)}
        </div>
      )}
    </>
  );
}
