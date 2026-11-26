"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { colors } from "@/constants/colors";
import { radius } from "@/constants/radius";
import { spacing } from "@/constants/spacing";
import { textStyles } from "@/constants/typography";
import { zIndex } from "@/constants/zIndex";

export type ToastVariant = "success" | "error" | "warning" | "info";

export type ToastInput = {
  id?: string;
  message: string;
  variant?: ToastVariant;
  durationMs?: number;
};

type ToastRecord = Required<Pick<ToastInput, "message">> & {
  id: string;
  variant: ToastVariant;
  durationMs: number;
};

type ToastContextValue = {
  showToast: (input: ToastInput) => string;
  dismissToast: (id: string) => void;
};

const DEFAULT_DURATION = 5000;

/** Pure helper for toast queue updates (duplicate id replacement). */
export function applyToastUpdate(prev: ToastRecord[], next: ToastRecord, replaceId?: string): ToastRecord[] {
  const filtered = replaceId ? prev.filter((t) => t.id !== replaceId) : prev;
  return [...filtered, next];
}

const variantColors: Record<ToastVariant, { bg: string; fg: string; border: string }> = {
  success: { bg: colors.semantic.successMuted, fg: colors.semantic.success, border: colors.semantic.success },
  error: { bg: colors.semantic.errorMuted, fg: colors.semantic.error, border: colors.semantic.error },
  warning: { bg: colors.semantic.warningMuted, fg: colors.semantic.warning, border: colors.semantic.warning },
  info: { bg: colors.semantic.infoMuted, fg: colors.semantic.info, border: colors.semantic.info },
};

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastRecord[]>([]);
  const timers = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());

  const dismissToast = useCallback((id: string) => {
    const timer = timers.current.get(id);
    if (timer) {
      clearTimeout(timer);
      timers.current.delete(id);
    }
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (input: ToastInput) => {
      const id = input.id ?? `toast-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const variant = input.variant ?? "info";
      const durationMs = input.durationMs ?? DEFAULT_DURATION;
      const record: ToastRecord = { id, message: input.message, variant, durationMs };
      setToasts((prev) => applyToastUpdate(prev, record, input.id));
      const existing = timers.current.get(id);
      if (existing) clearTimeout(existing);
      const timer = setTimeout(() => dismissToast(id), durationMs);
      timers.current.set(id, timer);
      return id;
    },
    [dismissToast],
  );

  useEffect(() => {
    const map = timers.current;
    return () => {
      for (const timer of map.values()) clearTimeout(timer);
      map.clear();
    };
  }, []);

  const value = useMemo(() => ({ showToast, dismissToast }), [dismissToast, showToast]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <ToastViewport toasts={toasts} onDismiss={dismissToast} />
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used within ToastProvider.");
  }
  return ctx;
}

function ToastViewport({
  toasts,
  onDismiss,
}: {
  toasts: ToastRecord[];
  onDismiss: (id: string) => void;
}) {
  if (toasts.length === 0) return null;
  return (
    <div
      aria-label="Notifications"
      aria-live="polite"
      className="fixed right-4 top-4 flex w-full max-w-sm flex-col"
      role="region"
      style={{ gap: spacing[2], zIndex: zIndex.toast, pointerEvents: "none" }}
    >
      {toasts.map((toast) => {
        const palette = variantColors[toast.variant];
        return (
          <div
            key={toast.id}
            className="flex items-start justify-between gap-3 shadow-sm"
            role="status"
            style={{
              backgroundColor: palette.bg,
              border: `1px solid ${palette.border}`,
              borderRadius: radius.medium,
              color: palette.fg,
              fontSize: textStyles.bodySmall.fontSize,
              lineHeight: textStyles.bodySmall.lineHeight,
              padding: spacing[3],
              pointerEvents: "auto",
            }}
          >
            <span>{toast.message}</span>
            <button
              aria-label="Dismiss notification"
              className="shrink-0 rounded px-1 leading-none"
              onClick={() => onDismiss(toast.id)}
              style={{ color: palette.fg, fontSize: textStyles.body.fontSize }}
              type="button"
            >
              ×
            </button>
          </div>
        );
      })}
    </div>
  );
}