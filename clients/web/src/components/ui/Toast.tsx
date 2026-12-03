import { useSyncExternalStore } from "react";

import { currentToast, subscribeToast } from "./toastStore";

/** Where the one toast shows (mounted once by the shell). Announced politely, never focused. */
export function ToastHost() {
  const toast = useSyncExternalStore(subscribeToast, currentToast, () => null);
  return (
    <div className="nx-toast-host" role="status" aria-live="polite" data-testid="toast-host">
      {toast ? (
        <div className="nx-toast" key={toast.id}>
          {toast.text}
        </div>
      ) : null}
    </div>
  );
}
