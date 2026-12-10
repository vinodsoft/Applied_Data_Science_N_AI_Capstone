import { useEffect, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { CheckCircle2, CircleAlert, X } from 'lucide-react';

export type ToastSwipeDirection = 'up' | 'down' | 'left' | 'right';

interface ToastProps {
  title: ReactNode;
  description?: ReactNode;
  variant?: 'default' | 'destructive';
  position?: 'top-left' | 'top-center' | 'top-right' | 'bottom-left' | 'bottom-center' | 'bottom-right';
  swipeDirection?: ToastSwipeDirection;
  duration?: number;
  onClose?: () => void;
}

const positionClasses = {
  'top-left': 'top-4 left-4',
  'top-center': 'top-4 left-1/2 -translate-x-1/2',
  'top-right': 'top-4 right-4',
  'bottom-left': 'bottom-4 left-4',
  'bottom-center': 'bottom-4 left-1/2 -translate-x-1/2',
  'bottom-right': 'bottom-4 right-4',
};

const swipeClasses: Record<ToastSwipeDirection, string> = {
  up: 'animate-in slide-in-from-bottom-4 fade-in-0',
  down: 'animate-in slide-in-from-top-4 fade-in-0',
  left: 'animate-in slide-in-from-right-4 fade-in-0',
  right: 'animate-in slide-in-from-left-4 fade-in-0',
};

export function Toast({
  title,
  description,
  variant = 'default',
  position = 'top-right',
  swipeDirection = 'up',
  duration = 5000,
  onClose,
}: ToastProps) {
  const [visible, setVisible] = useState(true);
  const isDestructive = variant === 'destructive';

  useEffect(() => {
    if (duration <= 0) return;
    const timeout = window.setTimeout(() => {
      setVisible(false);
      onClose?.();
    }, duration);
    return () => window.clearTimeout(timeout);
  }, [duration, onClose]);

  if (!visible || typeof document === 'undefined') return null;

  return createPortal(
    <div
      role="status"
      aria-live="polite"
      className={`pointer-events-auto fixed z-[70] w-[min(24rem,calc(100vw-2rem))] ${positionClasses[position]} ${swipeClasses[swipeDirection]} rounded-xl border bg-white p-4 shadow-lg ${
        isDestructive ? 'border-red-600 text-red-700' : 'border-slate-200 text-slate-900'
      }`}
    >
      <div className="flex gap-3">
        {isDestructive ? (
          <CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
        ) : (
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
        )}
        <div className="min-w-0 flex-1">
          <div className="text-sm font-semibold">{title}</div>
          {description ? <div className="mt-1 text-xs text-slate-600">{description}</div> : null}
        </div>
        <button
          type="button"
          aria-label="Close notification"
          className="text-slate-400 hover:text-slate-700"
          onClick={() => {
            setVisible(false);
            onClose?.();
          }}
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>,
    document.body,
  );
}
