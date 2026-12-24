const STYLES: Record<string, string> = {
  FOUND: "bg-slate-100 text-slate-700 border-slate-200",
  MATCHED: "bg-sky-50 text-sky-700 border-sky-200",
  PENDING_APPROVAL: "bg-amber-50 text-amber-800 border-amber-200",
  APPROVED: "bg-teal-50 text-teal-800 border-teal-200",
  SUBMITTED: "bg-emerald-50 text-emerald-800 border-emerald-200",
  SUCCESS: "bg-emerald-50 text-emerald-800 border-emerald-200",
  REJECTED: "bg-neutral-100 text-neutral-600 border-neutral-200",
  SKIPPED: "bg-neutral-100 text-neutral-600 border-neutral-200",
  FAILED: "bg-red-50 text-red-700 border-red-200",
};

export function StatusBadge({ status }: { status: string }) {
  const cls = STYLES[status] ?? "bg-neutral-100 text-neutral-700 border-neutral-200";
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[11px] font-medium leading-none tracking-tight ${cls}`}
    >
      {status}
    </span>
  );
}
