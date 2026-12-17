const VARIANT_MAP = {
  // Workflow / Agent / Case statuses
  COMPLETED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  SUCCESS: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  APPROVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  APPROVE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  AUTO_COMPLETED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  COMPLETE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  CONSISTENT: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  CLEAR: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  LOW: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  PRESENT: 'bg-emerald-50 text-emerald-700 border-emerald-200',

  RUNNING: 'bg-blue-50 text-blue-700 border-blue-200',
  READY_FOR_REVIEW: 'bg-blue-50 text-blue-700 border-blue-200',
  UNDER_REVIEW: 'bg-blue-50 text-blue-700 border-blue-200',

  PENDING: 'bg-slate-100 text-slate-700 border-slate-200',
  PENDING_APPROVAL: 'bg-amber-50 text-amber-800 border-amber-200',
  AWAITING_APPROVAL: 'bg-amber-50 text-amber-800 border-amber-200',
  REQUIRES_MANUAL_REVIEW: 'bg-orange-50 text-orange-800 border-orange-200',
  REFER_FOR_MANUAL_REVIEW: 'bg-orange-50 text-orange-800 border-orange-200',
  MANUAL_REVIEW_REQUESTED: 'bg-orange-50 text-orange-800 border-orange-200',
  INCOMPLETE: 'bg-amber-50 text-amber-800 border-amber-200',
  ELEVATED: 'bg-amber-50 text-amber-800 border-amber-200',
  MEDIUM: 'bg-amber-50 text-amber-800 border-amber-200',
  MISSING: 'bg-amber-50 text-amber-800 border-amber-200',
  SKIPPED: 'bg-slate-100 text-slate-600 border-slate-200',

  FAILED: 'bg-rose-50 text-rose-700 border-rose-200',
  REJECTED: 'bg-rose-50 text-rose-700 border-rose-200',
  REJECT: 'bg-rose-50 text-rose-700 border-rose-200',
  MISMATCH: 'bg-rose-50 text-rose-700 border-rose-200',
  HIGH_RISK: 'bg-rose-50 text-rose-700 border-rose-200',
  HIGH: 'bg-rose-50 text-rose-700 border-rose-200',
  EXPIRED: 'bg-rose-50 text-rose-700 border-rose-200',
};

export default function StatusBadge({ value }) {
  if (!value) return <span className="text-slate-400 text-xs">—</span>;
  const label = String(value).replaceAll('_', ' ');
  const cls = VARIANT_MAP[value] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${cls}`}
    >
      {label}
    </span>
  );
}
