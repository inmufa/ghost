import { useSyncExternalStore } from "react";

function watch(run: () => void) {
  window.addEventListener("online", run);
  window.addEventListener("offline", run);
  return () => {
    window.removeEventListener("online", run);
    window.removeEventListener("offline", run);
  };
}
/** Whether the phone has internet. */
export const useOnline = () => useSyncExternalStore(watch, () => navigator.onLine);
