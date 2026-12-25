import { useEffect } from "react";
import { Link, Route, Routes, useLocation, useNavigationType } from "react-router-dom";
import CompareTray from "./components/CompareTray";
import Header from "./components/Header";
import Message from "./components/Message";
import { ago } from "./format";
import { useStatus } from "./hooks";
import Compare from "./pages/Compare";
import Home from "./pages/Home";
import Product from "./pages/Product";
import Search from "./pages/Search";

function Footer() {
  const { data } = useStatus();
  return (
    <footer>
      <p>Prices in Canadian dollars, before tax and shipping. The store’s own page always has the final price.</p>
      {data && (
        <ul>
          {data.stores.map((s) => (
            <li key={s.slug}>
              <a href={s.url} target="_blank" rel="noopener noreferrer">{s.name}</a>{" "}
              {s.paused ? "unavailable right now" : s.checked_at ? `checked ${ago(s.checked_at)}` : "not checked yet"}
            </li>
          ))}
        </ul>
      )}
    </footer>
  );
}

export default function App() {
  const { pathname } = useLocation();
  const arrivedBy = useNavigationType();
  useEffect(() => {
    if (arrivedBy !== "POP") window.scrollTo(0, 0); // Back returns to where you were
  }, [pathname, arrivedBy]);
  return (
    <>
      <Header />
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/search" element={<Search />} />
          <Route path="/product/:id" element={<Product />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="*" element={<Message title="Page not found" action={<Link className="button" to="/">Go home</Link>}>The address may be mistyped.</Message>} />
        </Routes>
      </main>
      <Footer />
      <CompareTray />
    </>
  );
}
