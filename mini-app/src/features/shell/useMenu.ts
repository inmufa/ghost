import { useCallback, useState } from "react";

/** Remembers the button a menu grows out of. */
export function useMenu() {
  const [anchor, setAnchor] = useState<DOMRect | null>(null);
  const open = useCallback((el: Element) => setAnchor(el.getBoundingClientRect()), []);
  const close = useCallback(() => setAnchor(null), []);
  return { anchor, open, close };
}
