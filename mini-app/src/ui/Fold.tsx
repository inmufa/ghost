import type { ReactNode } from "react";

/** Opens and closes its content with its height. */
export function Fold({ isOpen, children }: { isOpen: boolean; children: ReactNode }) {
  return (
    <div className={isOpen ? "fold open" : "fold"} inert={!isOpen}>
      <div>{children}</div>
    </div>
  );
}
