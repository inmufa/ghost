import { telegram } from "@/lib/telegram";
import { readSetting, writeSetting } from "@/lib/storage";

/*
 * On an iPhone Telegram makes the page shorter 0.4 s after the keyboard starts to rise. So the page
 * lifts itself on focus by the height it remembers, and gives that lift back when the page shrinks.
 *
 * In the markup:
 *   data-lift    a box whose fields rise. Its styles leave room with var(--kb, 0px).
 *   data-rise    a part inside the box that glides to its new place. "middle" is for parts whose
 *                content stays in their middle.
 *   data-end     a list inside the box that stays at its end.
 *
 * The iPhone scrolls the whole page when a field is closer than 50 px to its keyboard. So until the
 * keyboard is up, the real field waits unseen higher on the page and a copy stands in its place.
 */

/** Close to the speed and the curve of the iPhone keyboard. */
const GLIDE = { duration: 260, easing: "cubic-bezier(.38,.7,.125,1)" };
/** A smaller change is a bar of the browser, not a keyboard. */
const SMALLEST = 60;
const SETTLED_MS = 300;
/** Without a keyboard by then, there is none: a real one is connected. */
const NONE_MS = 1500;
/** The usual height of an iPhone keyboard, as a part of the screen. */
const USUAL = 0.4;
/** The keyboard has looked at the place of the field by then. */
const HIDDEN_MS = 500;
/** The iPhone wants 50 px of its own under the field, and the page may be drawn smaller. */
const CLEAR = 64;
const KEY = "keyboard";
const FIELDS = "textarea, input:not([type=time], [type=date], [type=checkbox], [type=radio])";

interface Lift {
  box: HTMLElement;
  /** The room still kept for the keyboard, px. */
  room: number;
  /** Page height before the keyboard came. */
  full: number;
  hasShrunk: boolean;
  timer: ReturnType<typeof setTimeout> | undefined;
}

const isCalm = () => matchMedia("(prefers-reduced-motion:reduce)").matches;
const partsOf = (box: HTMLElement) => [
  ...(box.matches("[data-rise]") ? [box] : []),
  ...box.querySelectorAll<HTMLElement>("[data-rise]"),
];

/** The page itself. The window tells its new height one frame later than the layout has it. */
const pageHeight = () => document.documentElement.clientHeight;

/** Shows a copy of the field and holds the field above `limit`. Returns what ends this. */
function holdAbove(field: HTMLElement, limit: number, oldBottom: number) {
  const { top } = field.getBoundingClientRect();
  const up = Math.min(oldBottom - limit, top);
  const place = field.offsetParent;
  if (up <= 0 || !place) return () => {};
  const copy = field.cloneNode() as HTMLInputElement | HTMLTextAreaElement;
  copy.value = (field as HTMLInputElement | HTMLTextAreaElement).value;
  copy.removeAttribute("id");
  copy.inert = true;
  copy.setAttribute("aria-hidden", "true");
  const { offsetLeft, offsetTop, offsetWidth, offsetHeight } = field;
  Object.assign(copy.style, {
    position: "absolute",
    margin: "0",
    left: `${String(offsetLeft)}px`,
    top: `${String(offsetTop)}px`,
    width: `${String(offsetWidth)}px`,
    height: `${String(offsetHeight)}px`,
  });
  field.after(copy);
  copy.scrollTop = field.scrollTop;
  const away = { opacity: 0, transform: `translateY(${String(-up)}px)` };
  const hold = field.animate([away, away], HIDDEN_MS);
  const end = () => {
    copy.remove();
    hold.cancel();
    field.removeEventListener("input", end);
    field.removeEventListener("blur", end);
  };
  hold.onfinish = end;
  field.addEventListener("input", end);
  field.addEventListener("blur", end);
  return end;
}

/** Where the part is laid out, without the glide it may be in. */
function placeOf(part: HTMLElement) {
  const { top, bottom } = part.getBoundingClientRect();
  const shift = new DOMMatrix(getComputedStyle(part).transform).m42;
  return (part.dataset.rise === "middle" ? (top + bottom) / 2 : bottom) - shift;
}

function guess() {
  if (telegram()?.platform !== "ios") return 0;
  const known = readSetting(KEY);
  const height = known === null ? pageHeight() * USUAL : Number(known) || 0;
  return Math.min(Math.round(height), pageHeight() * 0.6);
}

export function followKeyboard() {
  let lift: Lift | null = null;
  /** The box that was open last. It still has to glide when the page grows back. */
  let box: HTMLElement | null = null;
  let places = new Map<HTMLElement, number>();
  let height = pageHeight();
  let frame = 0;
  let showField = () => {};

  const read = () => {
    places = new Map((box ? partsOf(box) : []).map((part) => [part, placeOf(part)]));
  };
  /** Makes the change at once and lets every part glide there from its old place. */
  function glide(change: () => void, limit = Infinity) {
    const old = places;
    change();
    box?.querySelectorAll("[data-end]").forEach((list) => {
      if (lift) list.scrollTop = list.scrollHeight;
    });
    read();
    if (isCalm()) return;
    places.forEach((place, part) => {
      const way = Math.max(-limit, Math.min(limit, (old.get(part) ?? place) - place));
      if (Math.abs(way) < 1) return;
      const composite = part.getAnimations().length ? "add" : "replace";
      part.animate(
        [{ transform: `translateY(${String(way)}px)` }, { transform: "translateY(0)" }],
        { ...GLIDE, composite },
      );
    });
  }
  const setRoom = (px: number) => {
    if (lift) lift.room = px;
    box?.style.setProperty("--kb", `${String(px)}px`);
  };

  function onFocus(e: FocusEvent) {
    const field = e.target as HTMLElement;
    const next = field.matches(FIELDS) ? field.closest<HTMLElement>("[data-lift]") : null;
    if (!next || lift?.box === next) return;
    clearTimeout(lift?.timer);
    box = next;
    read();
    const now: Lift = { box, room: 0, full: height, hasShrunk: false, timer: undefined };
    lift = now;
    now.timer = setTimeout(() => {
      // A height that is already known stays: this time the field may have been opened by the app.
      if (telegram()?.platform === "ios" && readSetting(KEY) === null) writeSetting(KEY, "0");
      read();
      glide(() => setRoom(0));
    }, NONE_MS);
    const room = guess();
    if (room) {
      const { bottom } = field.getBoundingClientRect();
      showField();
      showField = holdAbove(field, pageHeight() - room - CLEAR, bottom);
    }
    // The app first changes its own look for typing, then everything glides in one move.
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => glide(() => setRoom(now.hasShrunk ? now.room : guess())));
  }
  function onBlur() {
    if (!lift) return;
    read();
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const isStill = document.activeElement?.matches(FIELDS);
      if (!lift || (isStill && lift.box.contains(document.activeElement))) return;
      clearTimeout(lift.timer);
      lift = null;
      glide(() => setRoom(0));
    });
  }
  function onResize() {
    const shrunk = height - pageHeight();
    height = pageHeight();
    if (!shrunk || !box?.isConnected) return;
    if (shrunk > SMALLEST) showField();
    const now = lift;
    if (now && shrunk > 0) {
      now.hasShrunk ||= now.full - height > SMALLEST;
      if (now.hasShrunk) {
        clearTimeout(now.timer);
        now.timer = setTimeout(() => {
          if (telegram()?.platform === "ios") writeSetting(KEY, String(now.full - pageHeight()));
          read();
          glide(() => setRoom(0));
        }, SETTLED_MS);
      }
    }
    glide(() => setRoom(now ? Math.max(0, now.room - Math.max(0, shrunk)) : 0), Math.abs(shrunk));
  }

  document.addEventListener("focusin", onFocus, true);
  document.addEventListener("focusout", onBlur, true);
  const sizes = new ResizeObserver(onResize);
  sizes.observe(document.documentElement);
  return () => {
    clearTimeout(lift?.timer);
    cancelAnimationFrame(frame);
    document.removeEventListener("focusin", onFocus, true);
    document.removeEventListener("focusout", onBlur, true);
    sizes.disconnect();
  };
}
