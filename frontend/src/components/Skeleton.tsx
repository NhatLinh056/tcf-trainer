export default function PageSkeleton({ lines = 4 }: { lines?: number }) {
  return (
    <div className="skeleton-wrap" role="status" aria-live="polite">
      <span className="sr-only">Đang tải…</span>
      <div className="skeleton skeleton-title" aria-hidden="true" />
      {Array.from({ length: lines }).map((_, idx) => (
        <div
          key={idx}
          className="skeleton skeleton-line"
          style={{ width: idx === lines - 1 ? '62%' : '100%' }}
          aria-hidden="true"
        />
      ))}
    </div>
  )
}
