import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { X } from "lucide-react";

type Toast = {
  id: number;
  message: string;
  kind: "success" | "error" | "info";
};
type ToastContextValue = {
  showToast: (message: string, kind?: Toast["kind"]) => void;
};
const ToastContext = createContext<ToastContextValue | null>(null);
let toastId = 0;

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const timers = useRef(new Map<number, number>());
  const dismiss = useCallback((id: number) => {
    const timer = timers.current.get(id);
    if (timer !== undefined) {
      window.clearTimeout(timer);
      timers.current.delete(id);
    }
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);
  const showToast = useCallback(
    (message: string, kind: Toast["kind"] = "info") => {
      const id = ++toastId;
      setToasts((current) => [...current.slice(-2), { id, message, kind }]);
      const timer = window.setTimeout(() => {
        timers.current.delete(id);
        dismiss(id);
      }, 3_800);
      timers.current.set(id, timer);
    },
    [dismiss],
  );
  useEffect(
    () => () => {
      for (const timer of timers.current.values()) window.clearTimeout(timer);
      timers.current.clear();
    },
    [],
  );
  useEffect(() => {
    const visibleIds = new Set(toasts.map((toast) => toast.id));
    for (const [id, timer] of timers.current) {
      if (!visibleIds.has(id)) {
        window.clearTimeout(timer);
        timers.current.delete(id);
      }
    }
  }, [toasts]);
  const value = useMemo(() => ({ showToast }), [showToast]);
  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        className="toast-stack"
        aria-live="polite"
        aria-relevant="additions text"
      >
        {toasts.map((toast) => (
          <div
            className={`toast toast--${toast.kind}`}
            role="status"
            key={toast.id}
          >
            <span>{toast.message}</span>
            <button
              className="icon-button toast__dismiss"
              type="button"
              aria-label="Dismiss notification"
              onClick={() => dismiss(toast.id)}
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const value = useContext(ToastContext);
  if (!value) throw new Error("useToast must be used inside ToastProvider.");
  return value;
}
