import { patchApp, useApp } from "@/features/shell/app-store";
import { usePresence } from "@/ui/motion";

export function ToastBar() {
  const toast = useApp((s) => s.toast);
  const [shown] = usePresence(toast, 260);
  return (
    <div id="toast" role="status" className={toast ? "on" : ""}>
      {shown?.text}
      {shown?.undo && (
        <button
          onClick={() => {
            shown.undo?.();
            patchApp({ toast: null });
          }}
        >
          Undo
        </button>
      )}
    </div>
  );
}
