/**
 * Moves the parts of an inner page by `px` to the right. Safari does not hand a changing property
 * down to the layers in time, so each one gets its own.
 */
export function setPageShift(page: HTMLElement, px: number | null) {
  page.querySelectorAll<HTMLElement>(":scope > *").forEach((layer) => {
    if (px === null) layer.style.removeProperty("--d");
    else layer.style.setProperty("--d", `${String(px)}px`);
  });
}
