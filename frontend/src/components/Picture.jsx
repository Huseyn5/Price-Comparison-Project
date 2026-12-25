import { useState } from "react";
import Icon from "./Icon";

/** Any picture, or a category icon while there is none. The tile never changes size. */
export default function Picture({ src, category, alt = "", eager = false }) {
  const [failed, setFailed] = useState(null);
  const usable = src && failed !== src;
  return (
    <span className={`picture ${usable ? "" : "picture-empty"}`}>
      {usable ? (
        <img
          src={src} alt={alt} decoding="async" loading={eager ? "eager" : "lazy"}
          onError={() => setFailed(src)}
        />
      ) : (
        <Icon name={category} size={44} />
      )}
    </span>
  );
}
