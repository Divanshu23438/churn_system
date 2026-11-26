import React from 'react';

interface LoadingSkeletonProps {
  rows?: number;
  height?: string;
  className?: string;
}

export const LoadingSkeleton: React.FC<LoadingSkeletonProps> = ({
  rows = 4,
  height = 'h-6',
  className = '',
}) => {
  return (
    <div className={`w-full flex flex-col gap-3 animate-pulse p-4 ${className}`}>
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className={`w-full ${height} bg-surface-container-high rounded-md`}
          style={{ width: `${Math.max(45, 100 - i * 12)}%` }}
        />
      ))}
    </div>
  );
};

export const CardSkeleton: React.FC<{ count?: number }> = ({ count = 4 }) => {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
      {Array.from({ length: count }).map((_, i) => (
        <div
          key={i}
          className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col gap-3 animate-pulse"
        >
          <div className="flex justify-between items-center">
            <div className="w-24 h-4 bg-surface-container-high rounded" />
            <div className="w-5 h-5 bg-surface-container-high rounded-full" />
          </div>
          <div className="w-32 h-8 bg-surface-container-high rounded" />
          <div className="w-40 h-3 bg-surface-container-high rounded" />
        </div>
      ))}
    </div>
  );
};

interface ErrorBannerProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export const ErrorBanner: React.FC<ErrorBannerProps> = ({
  title = 'API Connection Error',
  message,
  onRetry,
}) => {
  return (
    <div className="p-4 rounded-lg bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900 flex items-start justify-between gap-3 text-red-900 dark:text-red-200">
      <div className="flex items-start gap-3">
        <span className="material-symbols-outlined text-[22px] text-primary mt-0.5">error</span>
        <div>
          <h4 className="font-bold text-[13px]">{title}</h4>
          <p className="text-[12px] text-red-700 dark:text-red-300 mt-0.5">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-3 py-1 text-[12px] font-semibold rounded bg-primary text-on-primary hover:bg-[#a00010] transition-colors shrink-0"
        >
          Retry
        </button>
      )}
    </div>
  );
};

interface EmptyStateProps {
  icon?: string;
  title: string;
  description: string;
  actionText?: string;
  onAction?: () => void;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon = 'inbox',
  title,
  description,
  actionText,
  onAction,
}) => {
  return (
    <div className="flex flex-col items-center justify-center p-12 text-center bg-surface-container-lowest border border-surface-variant rounded-lg">
      <div className="w-12 h-12 rounded-full bg-surface-container-low flex items-center justify-center text-secondary mb-3">
        <span className="material-symbols-outlined text-[28px]">{icon}</span>
      </div>
      <h3 className="font-bold text-[15px] text-on-surface">{title}</h3>
      <p className="text-[13px] text-secondary max-w-sm mt-1">{description}</p>
      {actionText && onAction && (
        <button
          onClick={onAction}
          className="mt-4 px-4 py-1.5 rounded-lg bg-primary text-on-primary font-semibold text-[12px] hover:bg-[#a00010] transition-colors"
        >
          {actionText}
        </button>
      )}
    </div>
  );
};
