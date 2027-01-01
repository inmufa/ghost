import { create } from "zustand";
import { readSetting, writeSetting } from "@/lib/storage";
import { isCalm } from "@/ui/motion";

export const THEMES = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System" },
] as const;
export type Theme = (typeof THEMES)[number]["value"];

const systemDark = () => matchMedia("(prefers-color-scheme:dark)");
const isDarkNow = (theme: Theme) => (theme === "system" ? systemDark().matches : theme === "dark");
const saved = THEMES.find((t) => t.value === readSetting("theme"))?.value ?? "dark";

export const useTheme = create<{ theme: Theme; isDark: boolean }>(() => ({
  theme: saved,
  isDark: isDarkNow(saved),
}));

function paint() {
  const { theme, isDark: wasDark } = useTheme.getState();
  const isDark = isDarkNow(theme);
  if (isDark === wasDark) return;
  useTheme.setState({ isDark });
  const draw = () => void (document.body.dataset.theme = isDark ? "dark" : "light");
  if (isCalm() || !document.startViewTransition) return draw();
  // The menu that was tapped closes first.
  setTimeout(() => document.startViewTransition(draw), 160);
}

export function setTheme(theme: Theme) {
  writeSetting("theme", theme);
  useTheme.setState({ theme });
  paint();
}

/** Repaints when the device switches between light and dark. */
export function followSystem() {
  const device = systemDark();
  device.addEventListener("change", paint);
  return () => device.removeEventListener("change", paint);
}
