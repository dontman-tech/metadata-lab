import { classNames } from "../lib/format";
import type { ToastMessage } from "../lib/types";
import { Icon } from "./Icon";

export function ToastStack({
  toasts,
  onDismiss,
}: {
  toasts: ToastMessage[];
  onDismiss: (id: number) => void;
}) {
  return (
    <div className="toast-stack" role="status" aria-live="polite">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={classNames("toast", `is-${toast.kind}`)}
        >
          <span className="toast-icon" aria-hidden="true">
            <Icon
              name={
                toast.kind === "success"
                  ? "check"
                  : toast.kind === "error"
                    ? "alert"
                    : "payload"
              }
              size={16}
            />
          </span>
          <div className="toast-copy">
            <strong>{toast.title}</strong>
            {toast.detail ? <span>{toast.detail}</span> : null}
          </div>
          <button
            type="button"
            className="toast-close"
            onClick={() => onDismiss(toast.id)}
            aria-label="Dismiss notification"
          >
            <Icon name="x" size={13} />
          </button>
        </div>
      ))}
    </div>
  );
}
