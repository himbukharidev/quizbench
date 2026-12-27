import type { ReactNode } from 'react';

export function PageLoader({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="page-loader" role="status" aria-live="polite">
      <span className="spinner spinner--lg" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function Spinner({ light = false }: { light?: boolean }) {
  return <span className={`spinner${light ? ' spinner--white' : ''}`} aria-hidden="true" />;
}

export function LineSkeleton({
  width = '100%',
  height = 14,
  className = '',
}: {
  width?: string | number;
  height?: number;
  className?: string;
}) {
  return (
    <span
      className={`skeleton ${className}`}
      style={{ width, height }}
      aria-hidden="true"
    />
  );
}

export function PageSkeleton() {
  return (
    <div className="page-skeleton" aria-busy="true" aria-label="Loading page">
      <LineSkeleton width="28%" height={13} />
      <div style={{ height: 12 }} />
      <LineSkeleton width="min(520px, 82%)" height={46} />
      <div style={{ height: 14 }} />
      <LineSkeleton width="min(460px, 70%)" height={16} />
      <div style={{ height: 32 }} />
      <LineSkeleton width="100%" height={180} />
    </div>
  );
}

export function ErrorPanel({
  title = 'Could not load this',
  message,
  onRetry,
  retryLabel = 'Try again',
  children,
  className = '',
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <div className={`error-panel ${className}`} role="alert">
      <span className="error-panel__icon" aria-hidden="true">
        !
      </span>
      <div className="error-panel__body">
        <p className="error-panel__title">{title}</p>
        <p className="error-panel__msg">{message}</p>
        {onRetry && (
          <button type="button" className="btn btn--ghost btn--sm" onClick={onRetry}>
            {retryLabel}
          </button>
        )}
        {children}
      </div>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  children,
  action,
}: {
  icon: ReactNode;
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <div className="empty-state__icon" aria-hidden="true">
        {icon}
      </div>
      <h3 className="empty-state__title">{title}</h3>
      <p className="empty-state__text">{children}</p>
      {action && <div className="empty-state__action">{action}</div>}
    </div>
  );
}
