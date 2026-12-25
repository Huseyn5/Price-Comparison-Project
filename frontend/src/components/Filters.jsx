import { useDebouncedText } from "../hooks";

const digits = (text) => text.replace(/[^\d.]/g, "").replace(/(\..*)\./g, "$1");

function PriceBox({ label, value, onCommit }) {
  const [text, setText, flush] = useDebouncedText(value, onCommit, 400);
  return (
    <label className="price-box">
      <span>{label}</span>
      <input
        inputMode="decimal" placeholder="Any" maxLength={8} value={text} aria-label={`${label} price`}
        onChange={(event) => setText(digits(event.target.value))}
        onBlur={() => flush()} onKeyDown={(event) => event.key === "Enter" && flush()}
      />
    </label>
  );
}

function Choices({ title, options, value, onChange, all }) {
  return (
    <fieldset>
      <legend>{title}</legend>
      <div className="choices">
        {[{ slug: "", name: all }, ...options].map((option) => (
          <button
            type="button" key={option.slug} aria-pressed={value === option.slug}
            onClick={() => onChange(option.slug)}
          >
            {option.name}
            {option.count != null && <small>{option.count}</small>}
          </button>
        ))}
      </div>
    </fieldset>
  );
}

function Toggle({ label, value, onChange }) {
  return (
    <label className="toggle">
      {label}
      <input type="checkbox" role="switch" checked={value === "1"} onChange={(e) => onChange(e.target.checked ? "1" : "")} />
    </label>
  );
}

/** Keep the chosen option listed even when the other filters leave it with no products. */
function withChosen(options, chosen) {
  return !chosen || options.some((o) => o.slug === chosen)
    ? options
    : [...options, { slug: chosen, name: chosen.replace(/-/g, " "), count: 0 }];
}

export default function Filters({ filters, setFilters, categories, stores }) {
  return (
    <>
      <Choices
        title="Category" all="All" options={withChosen(categories, filters.category)} value={filters.category}
        onChange={(category) => setFilters({ category })}
      />
      <fieldset>
        <legend>Price</legend>
        <div className="price-boxes">
          <PriceBox label="Min" value={filters.min} onCommit={(min) => setFilters({ min }, { replace: true })} />
          <PriceBox label="Max" value={filters.max} onCommit={(max) => setFilters({ max }, { replace: true })} />
        </div>
      </fieldset>
      <Choices
        title="Store" all="All" options={withChosen(stores, filters.store)} value={filters.store}
        onChange={(store) => setFilters({ store })}
      />
      <fieldset>
        <legend>Show only</legend>
        <Toggle label="In stock" value={filters.in_stock} onChange={(in_stock) => setFilters({ in_stock })} />
        <Toggle label="Sold at several stores" value={filters.compare} onChange={(compare) => setFilters({ compare })} />
      </fieldset>
    </>
  );
}
