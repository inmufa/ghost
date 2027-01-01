import { useOnline } from "@/lib/useOnline";

/** Stays at the top, between Telegram's own buttons, until the internet is back. */
export function OfflinePill() {
  const isOnline = useOnline();
  return (
    <div id="offline" role="status" className={isOnline ? "" : "on"}>
      {!isOnline && "No internet"}
    </div>
  );
}
