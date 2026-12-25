import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { get } from "../api";
import { useDebouncedText, useFilters } from "../hooks";
import Icon from "./Icon";

export default function Header() {
  const [filters, setFilters] = useFilters();
  const [text, setText, flush] = useDebouncedText(filters.q, (q) => setFilters({ q: q.trim() }, { replace: true }));
  const { data } = useQuery({ queryKey: ["home"], queryFn: ({ signal }) => get("/home", signal) });
  const [theme, setTheme] = useState(document.documentElement.dataset.theme || "light");

  const switchTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    setTheme(next);
    try {
      localStorage.setItem("theme", next);
    } catch {
      // Private browsing: the choice lasts until the tab closes.
    }
  };

  return (
    <header className="header glass">
      <Link to="/" className="logo" aria-label="PriceCompare home">
        <img src="/favicon.svg" alt="" width="28" height="28" />
        <span>PriceCompare</span>
      </Link>
      <form
        className="search" role="search"
        onSubmit={(event) => {
          event.preventDefault();
          flush();
          event.currentTarget.querySelector("input").blur();
        }}
      >
        <select
          aria-label="Category" value={filters.category}
          onChange={(event) => setFilters({ category: event.target.value })}
        >
          <option value="">All categories</option>
          {data?.categories.map((c) => (
            <option key={c.slug} value={c.slug}>{c.name} ({c.count})</option>
          ))}
        </select>
        <input
          type="search" aria-label="Search products" placeholder="Search products" enterKeyHint="search"
          autoComplete="off" maxLength={100} value={text} onChange={(event) => setText(event.target.value)}
        />
        <button type="submit" className="round" aria-label="Search">
          <Icon name="search" />
        </button>
      </form>
      <button
        type="button" className="round" onClick={switchTheme}
        aria-label={theme === "dark" ? "Use light theme" : "Use dark theme"}
      >
        <Icon name={theme === "dark" ? "sun" : "moon"} />
      </button>
    </header>
  );
}
