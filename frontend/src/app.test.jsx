import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";
import PriceHistory from "./components/PriceHistory";
import { ago } from "./format";
import { useCompare } from "./hooks";

const product = {
  id: 7, name: "ASUS OLED Monitor", brand: "ASUS", condition: "new", category: "monitors", category_name: "Monitors",
  image: null, image_large: null, price: 649, regular_price: 899, discount: 28, offer_count: 2, in_stock: true, best_store: "Visions",
};
const categories = [{ slug: "monitors", name: "Monitors", count: 1, image: null }];
let requests, address, broken;

function Address() {
  const { pathname, search } = useLocation();
  address = pathname + search;
  return null;
}

beforeEach(() => {
  requests = [];
  broken = false;
  window.scrollTo = () => {};
  vi.stubGlobal("fetch", vi.fn(async (url, options) => {
    requests.push(`${options?.method || "GET"} ${url}`);
    if (broken) throw new TypeError("offline");
    const body = url.includes("/api/home") ? { categories, compare: [product], deals: [], recent: [product] }
      : url.includes("/api/products?") ? { items: [product], total: 1, page: 1, pages: 1, categories, stores: [] }
      : url.includes("/api/searches") ? { id: 1, status: "pending", done: 0, total: 0, found: 0 }
      : url.includes("/api/jobs") ? { id: 1, status: "done", done: 2, total: 2, found: 1 }
      : { worker_online: true, products: 1, stores: [] };
    return { ok: true, status: 200, json: async () => body };
  }));
});
afterEach(cleanup);

function open(path = "/") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}><App /><Address /></MemoryRouter>
    </QueryClientProvider>,
  );
}

test("home shows stored products without a search", async () => {
  open();
  expect(await screen.findByText("Compare across stores")).toBeInTheDocument();
  expect(screen.getAllByText("ASUS OLED Monitor")).toHaveLength(2);
});

test("typing sends one request for the finished word, then asks the stores", async () => {
  open();
  await userEvent.type(screen.getByRole("searchbox"), "oled");
  await waitFor(() => expect(address).toBe("/search?q=oled"));
  await waitFor(() => expect(requests).toContain("POST /api/searches"), { timeout: 3000 });
  expect(requests.filter((r) => r.includes("/api/products?"))[0]).toContain("q=oled");
  expect(await screen.findByText("Prices checked with the stores.")).toBeInTheDocument();
});

test("the category drop-down filters and combines with the search", async () => {
  open("/search?q=oled");
  await screen.findByRole("option", { name: "Monitors (1)" });
  await userEvent.selectOptions(screen.getByLabelText("Category"), "monitors");
  expect(address).toBe("/search?q=oled&category=monitors");
});

test("emptying a price box removes the limit instead of hiding everything", async () => {
  open("/search?min=500");
  const box = (await screen.findAllByLabelText("Min price"))[0];
  await userEvent.clear(box);
  fireEvent.blur(box);
  await waitFor(() => expect(address).toBe("/search"));
  expect(await screen.findByText("ASUS OLED Monitor")).toBeInTheDocument();
});

test("a server failure is explained and can be retried", async () => {
  broken = true;
  open("/search");
  expect(await screen.findByText(/Can't reach the server/)).toBeInTheDocument();
  broken = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("ASUS OLED Monitor")).toBeInTheDocument();
});

test("picking a product opens the compare tray", async () => {
  open("/search");
  await userEvent.click(await screen.findByRole("button", { name: /Add to compare/ }));
  expect(screen.getByText("Add one more")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Clear" }));
  expect(screen.queryByText("Add one more")).not.toBeInTheDocument();
});

test("two quick picks are both kept", () => {
  let compare;
  const Probe = () => { compare = useCompare(); return null; };
  render(<Probe />);
  const { toggle, clear } = compare;
  act(() => { toggle({ id: 1 }); toggle({ id: 2 }); });
  expect(compare.items.map((p) => p.id)).toEqual([1, 2]);
  act(clear);
});

test("price history waits for a change, then draws a line", () => {
  const offer = { id: 1, store: "Visions", history: [{ at: 1000, price: 100 }] };
  const { rerender, container } = render(<PriceHistory offers={[offer]} now={9000} />);
  expect(screen.getByText(/after the first price change/)).toBeInTheDocument();
  rerender(<PriceHistory offers={[{ ...offer, history: [...offer.history, { at: 5000, price: 80 }] }]} now={9000} />);
  expect(container.querySelector("path").getAttribute("d")).not.toContain("NaN");
});

test("relative times", () => {
  expect(ago(1000, 1030)).toBe("just now");
  expect(ago(1000, 1000 + 7300)).toBe("2 hours ago");
});
