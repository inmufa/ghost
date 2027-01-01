import { telegram } from "@/lib/telegram";

export type Buzz = "tap" | "select" | "success" | "error";
const PATTERN: Record<Buzz, number | number[]> = {
  tap: 10,
  select: 6,
  success: [10, 60, 14],
  error: [20, 50, 20, 50, 20],
};

/** Telegram's own haptics in the Mini App, plain vibration on Android. iPhone Safari has neither. */
export function haptic(kind: Buzz = "tap") {
  const feedback = telegram()?.HapticFeedback;
  if (!feedback) return void navigator.vibrate?.(PATTERN[kind]);
  if (kind === "tap") feedback.impactOccurred("light");
  else if (kind === "select") feedback.selectionChanged();
  else feedback.notificationOccurred(kind);
}
