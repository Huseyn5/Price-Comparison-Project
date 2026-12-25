const PATHS = {
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm5 12 4.5 4.5",
  close: "M6 6l12 12M18 6 6 18",
  sliders: "M4 7h10M18 7h2M4 17h2M10 17h10M14 4.5v5M10 14.5v5",
  sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M18.7 5.3l-1.4 1.4M6.7 17.3l-1.4 1.4",
  moon: "M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z",
  plus: "M12 5v14M5 12h14",
  check: "M5 12.5 10 17.5 19.5 7",
  out: "M8 16 17 7M9 7h8v8",
  chevron: "M9 5l7 7-7 7",
  laptops: "M5 5h14v10H5zM2.5 19h19",
  phones: "M8 3h8a1.5 1.5 0 0 1 1.5 1.5v15A1.5 1.5 0 0 1 16 21H8a1.5 1.5 0 0 1-1.5-1.5v-15A1.5 1.5 0 0 1 8 3ZM11 18h2",
  tablets: "M6 3h12a1.5 1.5 0 0 1 1.5 1.5v15A1.5 1.5 0 0 1 18 21H6a1.5 1.5 0 0 1-1.5-1.5v-15A1.5 1.5 0 0 1 6 3ZM11 18h2",
  smartwatches: "M8 7h8v10H8zM9 7l.7-4h4.6l.7 4M9 17l.7 4h4.6l.7-4",
  monitors: "M3.5 4.5h17v12h-17zM12 16.5v3.5M8 20h8",
  headphones: "M4 15v-3a8 8 0 0 1 16 0v3M4 14h3v6H4zM17 14h3v6h-3z",
  speakers: "M7 3h10v18H7zM12 11a3 3 0 1 0 0 6 3 3 0 0 0 0-6ZM12 6.5v.1",
  cameras: "M3.5 8h4l1.5-2.5h6L16.5 8h4v11h-17zM12 10a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z",
  "graphics-cards": "M3 6v14M3 8h18v8H3M7.5 16v2.5h6V16M15.5 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z",
  storage: "M4 6h16v12H4zM8 10v4M12 10v4M16.5 14v.1",
  other: "M12 3 20 7.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
};

export default function Icon({ name, size = 20 }) {
  return (
    <svg
      className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"
    >
      <path d={PATHS[name] || PATHS.other} />
    </svg>
  );
}
