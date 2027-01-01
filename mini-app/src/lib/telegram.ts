interface Inset {
  top?: number;
  bottom?: number;
}
export interface TelegramUser {
  id: number;
  first_name: string;
  last_name?: string;
  username?: string;
  /** The language of the Telegram app, such as "ru". */
  language_code?: string;
  photo_url?: string;
}
interface TelegramApp {
  initData: string;
  initDataUnsafe: { start_param?: string; user?: TelegramUser };
  platform: string;
  safeAreaInset?: Inset;
  contentSafeAreaInset?: Inset;
  HapticFeedback: {
    impactOccurred: (style: "light") => void;
    selectionChanged: () => void;
    notificationOccurred: (kind: "success" | "error") => void;
  };
  BackButton: { show: () => void; hide: () => void; onClick: (run: () => void) => void };
  isVersionAtLeast: (version: string) => boolean;
  ready: () => void;
  expand: () => void;
  disableVerticalSwipes: () => void;
  requestFullscreen: () => void;
  setHeaderColor: (color: string) => void;
  setBackgroundColor: (color: string) => void;
  setBottomBarColor: (color: string) => void;
  onEvent: (name: string, run: () => void) => void;
}
declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramApp };
  }
}

const SCRIPT = "https://telegram.org/js/telegram-web-app.js";
const SCRIPT_WAIT_MS = 8000;
const isInside = () => location.hash.includes("tgWebAppData=");

/** The Mini App bridge, or null in a normal browser. */
export function telegram(): TelegramApp | null {
  const app = typeof window === "undefined" ? undefined : window.Telegram?.WebApp;
  return app?.initData ? app : null;
}

function followSafeArea(app: TelegramApp) {
  const root = document.documentElement.style;
  // Telegram counts in the phone's own pixels, the page may be drawn larger.
  const scale = window.visualViewport?.scale ?? 1;
  const read = () => {
    const top = (app.safeAreaInset?.top ?? 0) + (app.contentSafeAreaInset?.top ?? 0);
    root.setProperty("--top", `${top / scale}px`);
    root.setProperty("--low", `${(app.safeAreaInset?.bottom ?? 0) / scale}px`);
  };
  ["safeAreaChanged", "contentSafeAreaChanged", "fullscreenChanged"].forEach((name) =>
    app.onEvent(name, read),
  );
  read();
}

function followTheme(app: TelegramApp) {
  if (!app.isVersionAtLeast("6.1")) return;
  const paint = () => {
    const color = getComputedStyle(document.body).getPropertyValue("--bg").trim();
    app.setHeaderColor(color);
    app.setBackgroundColor(color);
    if (app.isVersionAtLeast("7.10")) app.setBottomBarColor(color);
  };
  paint();
  new MutationObserver(paint).observe(document.body, { attributeFilter: ["data-theme"] });
}

function start(app: TelegramApp) {
  app.ready();
  app.expand();
  if (app.isVersionAtLeast("7.7")) app.disableVerticalSwipes();
  if (app.isVersionAtLeast("8.0") && ["ios", "android"].includes(app.platform)) {
    app.requestFullscreen();
  }
  followSafeArea(app);
  followTheme(app);
}

let starting: Promise<TelegramApp | null> | undefined;

/** Loads Telegram's script, but only when Telegram opened this page. */
export function startTelegram(): Promise<TelegramApp | null> {
  starting ??= new Promise((resolve) => {
    if (!isInside()) return resolve(null);
    const script = document.createElement("script");
    script.src = SCRIPT;
    script.onerror = () => resolve(null);
    // Where telegram.org is blocked the script may hang without an error.
    setTimeout(() => resolve(null), SCRIPT_WAIT_MS);
    script.onload = () => {
      const app = telegram();
      if (app) start(app);
      resolve(app);
    };
    document.head.append(script);
  });
  return starting;
}

let onBack: (() => void) | null = null;
let isWired = false;

/** Shows Telegram's own back button while there is somewhere to go back to. */
export function setBackButton(run: (() => void) | null) {
  const app = telegram();
  if (!app?.isVersionAtLeast("6.1")) return;
  onBack = run;
  if (!isWired) app.BackButton.onClick(() => onBack?.());
  isWired = true;
  if (run) app.BackButton.show();
  else app.BackButton.hide();
}
