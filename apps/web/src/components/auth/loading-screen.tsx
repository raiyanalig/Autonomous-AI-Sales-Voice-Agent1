export function LoadingScreen({ label = "Loading your workspace…" }: { label?: string }) {
  return (
    <div className="flex min-h-dvh items-center justify-center bg-canvas px-4">
      <div className="flex flex-col items-center gap-3">
        <span
          aria-hidden="true"
          className="size-8 animate-spin rounded-full border-2 border-line border-t-brand"
        />
        <p className="text-sm text-ink-muted" role="status">
          {label}
        </p>
      </div>
    </div>
  );
}
