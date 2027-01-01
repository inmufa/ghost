import { useData } from "@/features/data/store";
import { useOnline } from "@/lib/useOnline";

/** Stays at the top, between Telegram's own buttons, until changes come in again. */
export function OfflinePill() {
  const isOnline = useOnline();
  const isLive = useData((s) => s.isLive);
  const text = isOnline ? "Connecting" : "No internet";
  const isShown = !isOnline || !isLive;
  return (
    <div id="offline" role="status" className={isShown ? "on" : ""}>
      {isShown && text}
    </div>
  );
}
