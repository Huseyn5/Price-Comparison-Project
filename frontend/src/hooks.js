import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { get, post } from "./api";

/** Filters live in the address bar, so Back, reload and sharing a link all work. */
export const FILTER_KEYS = ["q", "category", "store", "min", "max", "in_stock", "compare", "sort"];

export function useFilters() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const latest = useRef(params);
  latest.current = params;

  const filters = useMemo(
    () => Object.fromEntries(FILTER_KEYS.map((key) => [key, params.get(key) || ""])),
    [params],
  );
  const setFilters = useCallback(
    (changes, { replace = false } = {}) => {
      const next = new URLSearchParams(pathname === "/search" ? latest.current : undefined);
      for (const [key, value] of Object.entries(changes)) {
        if (value) next.set(key, value);
        else next.delete(key);
      }
      latest.current = next; // two quick changes must not overwrite each other
      navigate(`/search?${next}`, { replace: replace && pathname === "/search" });
    },
    [navigate, pathname],
  );
  return [filters, setFilters];
}

/** A text box that feels instant while its effect waits for a pause in typing. */
export function useDebouncedText(value, commit, delay = 250) {
  const [text, setText] = useState(value);
  const timer = useRef();
  const sent = useRef(value);
  const save = useRef(commit);
  save.current = commit;

  useEffect(() => {
    if (value !== sent.current) {
      clearTimeout(timer.current); // changed elsewhere (Back button, cleared filters)
      sent.current = value;
      setText(value);
    }
  }, [value]);
  useEffect(() => () => clearTimeout(timer.current), []);

  const flush = (next = text) => {
    clearTimeout(timer.current);
    if (next !== sent.current) {
      sent.current = next;
      save.current(next);
    }
  };
  const change = (next) => {
    setText(next);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => flush(next), delay);
  };
  return [text, change, flush];
}

/**
 * Ask the scraper for fresh prices, follow its progress and reload `refreshKey` as results arrive.
 * `path` null means there is nothing to check.
 */
export function useLiveCheck(path, body, refreshKey, wait = 0) {
  const client = useQueryClient();
  const { mutate, data: started, reset, error } = useMutation({ mutationFn: () => post(path, body) });
  const signature = path && JSON.stringify([path, body]);

  useEffect(() => {
    reset();
    if (!signature) return undefined;
    const timer = setTimeout(() => mutate(), wait);
    return () => clearTimeout(timer);
  }, [signature, wait, mutate, reset]);

  const { data: job = started } = useQuery({
    queryKey: ["job", started?.id],
    queryFn: ({ signal }) => get(`/jobs/${started.id}`, signal),
    enabled: Boolean(started) && started.status !== "done",
    refetchInterval: (query) => (["done", "failed"].includes(query.state.data?.status) ? false : 1500),
    staleTime: 0,
  });

  const found = job?.found ?? 0;
  const seen = useRef(0);
  useEffect(() => {
    if (found > seen.current && started?.status !== "done") client.invalidateQueries({ queryKey: refreshKey });
    seen.current = found;
    // refreshKey is a fresh array on every render; `found` is what matters.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [found, client]);

  // Pictures are downloaded after the prices, so look again a few times once the check is over.
  const finished = found > 0 && job?.status === "done" && started?.status !== "done";
  useEffect(() => {
    if (!finished) return undefined;
    const timers = [6, 15, 30, 60].map((seconds) =>
      setTimeout(() => client.invalidateQueries({ queryKey: refreshKey }), seconds * 1000));
    return () => timers.forEach(clearTimeout);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [finished, signature, client]);

  return { job: started ? job : null, error };
}

export const useStatus = () =>
  useQuery({ queryKey: ["status"], queryFn: ({ signal }) => get("/status", signal), refetchInterval: 30_000 });

/* ---- products picked for comparison, kept between visits ---- */
export const MAX_COMPARE = 4;
const listeners = new Set();
const EMPTY = [];
let picked;

function readPicked() {
  if (!picked) {
    try {
      const saved = JSON.parse(localStorage.getItem("compare"));
      picked = Array.isArray(saved) ? saved.filter((p) => p?.id).slice(0, MAX_COMPARE) : EMPTY;
    } catch {
      picked = EMPTY;
    }
  }
  return picked;
}

function writePicked(next) {
  picked = next;
  try {
    localStorage.setItem("compare", JSON.stringify(next));
  } catch {
    // Private browsing: the list simply lasts until the tab closes.
  }
  listeners.forEach((listener) => listener());
}

export function useCompare() {
  const items = useSyncExternalStore((listener) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
  }, readPicked);
  return {
    items,
    full: items.length >= MAX_COMPARE,
    has: (id) => items.some((p) => p.id === id),
    toggle: ({ id, name, image, category }) => {
      const current = readPicked(); // not `items`, which is out of date between two quick clicks
      if (current.some((p) => p.id === id)) writePicked(current.filter((p) => p.id !== id));
      else if (current.length < MAX_COMPARE) writePicked([...current, { id, name, image, category }]);
    },
    clear: () => writePicked(EMPTY),
  };
}
