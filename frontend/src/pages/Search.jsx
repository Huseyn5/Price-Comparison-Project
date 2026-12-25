import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { get } from "../api";
import Filters from "../components/Filters";
import Icon from "../components/Icon";
import LiveStatus from "../components/LiveStatus";
import Message from "../components/Message";
import ProductCard from "../components/ProductCard";
import { FILTER_KEYS, useFilters, useLiveCheck } from "../hooks";

const SORTS = [
  ["", "Featured"], ["price-low", "Price: low to high"], ["price-high", "Price: high to low"],
  ["discount", "Biggest discount"], ["newest", "Newest"],
];

export default function Search() {
  const [filters, setFilters] = useFilters();
  const sheet = useRef(null);
  const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v)).toString();

  const { data, error, refetch, isPlaceholderData, hasNextPage, fetchNextPage, isFetchingNextPage } = useInfiniteQuery({
    queryKey: ["products", query],
    queryFn: ({ pageParam, signal }) => get(`/products?${query}&page=${pageParam}`, signal),
    initialPageParam: 1,
    getNextPageParam: (last) => (last.page < last.pages ? last.page + 1 : undefined),
    placeholderData: keepPreviousData,
  });

  // Saved results show at once; the stores are only asked after typing has clearly stopped.
  const live = useLiveCheck(filters.q.length > 2 ? "/searches" : null, { q: filters.q }, ["products"], 1200);

  useEffect(() => {
    document.title = filters.q ? `${filters.q} – PriceCompare` : "Browse – PriceCompare";
    return () => { document.title = "PriceCompare"; };
  }, [filters.q]);

  const first = data?.pages[0];
  const items = data?.pages.flatMap((p) => p.items) ?? [];
  const unique = [...new Map(items.map((p) => [p.id, p])).values()]; // new finds can shift the pages
  const reset = () => setFilters(Object.fromEntries(FILTER_KEYS.filter((k) => k !== "q").map((k) => [k, ""])));
  const active = ["category", "store", "min", "max", "in_stock", "compare"].filter((k) => filters[k]).length;
  const checking = live.job && !["done", "failed"].includes(live.job.status);
  const panel = (
    <Filters filters={filters} setFilters={setFilters} categories={first?.categories ?? []} stores={first?.stores ?? []} />
  );

  return (
    <div className="results">
      <aside className="sidebar glass" aria-label="Filters">{panel}</aside>
      <section>
        <div className="results-head">
          <div>
            <h1>{filters.q ? `“${filters.q}”` : first?.categories.find((c) => c.slug === filters.category)?.name || "All products"}</h1>
            <p className="muted" aria-live="polite">{first ? `${first.total} ${first.total === 1 ? "product" : "products"}` : " "}</p>
          </div>
          <div className="results-tools">
            {active > 0 && <button type="button" className="link" onClick={reset}>Clear filters</button>}
            <button type="button" className="button quiet only-small" onClick={() => sheet.current.showModal()}>
              <Icon name="sliders" size={18} /> Filters{active ? ` (${active})` : ""}
            </button>
            <select aria-label="Sort by" value={filters.sort} onChange={(e) => setFilters({ sort: e.target.value }, { replace: true })}>
              {SORTS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
        </div>
        {(checking || live.error || unique.length > 0) && <LiveStatus {...live} />}

        {error && !data ? (
          <Message title="Results didn't load" action={<button type="button" className="button" onClick={() => refetch()}>Try again</button>}>{error.message}</Message>
        ) : !data ? (
          <div className="grid" aria-busy="true" aria-label="Loading">
            {Array.from({ length: 8 }, (_, i) => <div key={i} className="card skeleton" />)}
          </div>
        ) : unique.length ? (
          <>
            <div className={`grid ${isPlaceholderData ? "is-updating" : ""}`}>
              {unique.map((p) => <ProductCard key={p.id} product={p} />)}
            </div>
            {hasNextPage && (
              <button type="button" className="button quiet more" disabled={isFetchingNextPage} onClick={() => fetchNextPage()}>
                {isFetchingNextPage ? "Loading…" : "Show more"}
              </button>
            )}
          </>
        ) : (
          <Message
            title={checking ? "Nothing saved yet" : "No matches"}
            action={active > 0 && <button type="button" className="button" onClick={reset}>Clear filters</button>}
          >
            {checking ? "Results will appear here as the stores answer." : active ? "Try removing a filter." : "The stores we follow don’t seem to list this. Try fewer words or a model number."}
          </Message>
        )}
      </section>

      <dialog ref={sheet} className="sheet glass" aria-label="Filters" onClick={(e) => e.target === sheet.current && sheet.current.close()}>
        <div className="sheet-body">
          {panel}
          <button type="button" className="button" onClick={() => sheet.current.close()}>Show {first?.total === 1 ? "1 product" : `${first?.total ?? ""} products`}</button>
        </div>
      </dialog>
    </div>
  );
}
