import { CheckCircle2, CircleAlert } from 'lucide-react';
import { createPortal } from 'react-dom';

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';

type AlertPosition =
  | 'top-left'
  | 'top-center'
  | 'top-right'
  | 'bottom-left'
  | 'bottom-center'
  | 'bottom-right';

type StatusAlertProps = {
  title: string;
  description?: string;
  variant?: 'default' | 'destructive';
  floating?: boolean;
  position?: AlertPosition;
  className?: string;
};

const floatingPositionClasses: Record<AlertPosition, string> = {
  'top-left': 'top-4 left-4',
  'top-center': 'top-4 left-1/2 -translate-x-1/2',
  'top-right': 'top-4 right-4',
  'bottom-left': 'bottom-4 left-4',
  'bottom-center': 'bottom-4 left-1/2 -translate-x-1/2',
  'bottom-right': 'bottom-4 right-4',
};

export function StatusAlert({
  title,
  description,
  variant = 'default',
  floating = false,
  position = 'top-right',
  className,
}: StatusAlertProps) {
  const isDestructive = variant === 'destructive';

  const content = (
    <Alert
      variant={isDestructive ? 'destructive' : 'default'}
      className={isDestructive ? ' border-red-600 bg-red-50 text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-50' : className}
    >
      {isDestructive ? (
        <CircleAlert className="h-4 w-4" />
      ) : (
        <CheckCircle2 className="h-4 w-4" />
      )}
      <AlertTitle>{title}</AlertTitle>
      {description ? <AlertDescription>{description}</AlertDescription> : null}
    </Alert>
  );

  if (floating) {
    const portalRoot = typeof document !== 'undefined' ? document.body : null;

    if (!portalRoot) {
      return content;
    }

    return createPortal(
      <div
        className={`pointer-events-auto fixed z-[60] w-[min(24rem,calc(100vw-2rem))] ${floatingPositionClasses[position]}`}
      >
        {content}
      </div>,
      portalRoot,
    );
  }

  return content;
}
