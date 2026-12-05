import {
  AlertTriangle,
  CheckCircle2,
  Inbox,
  Loader2,
  X,
} from "lucide-react";

export function PageHeader({ eyebrow, title, subtitle, actions }) {
  return (
    <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && (
          <p className="mb-1 text-xs font-semibold uppercase tracking-[0.2em] text-brand-300">
            {eyebrow}
          </p>
        )}
        <h1 className="text-2xl font-bold text-white sm:text-3xl">{title}</h1>
        {subtitle && <p className="mt-1.5 max-w-2xl text-sm text-slate-400">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Panel({ title, subtitle, actions, children, className = "" }) {
  return (
    <section className={`panel ${className}`}>
      {(title || actions) && (
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            {title && <h2 className="section-title">{title}</h2>}
            {subtitle && <p className="mt-1 text-sm text-slate-400">{subtitle}</p>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

const TONES = {
  brand: "from-brand-600/20 to-brand-500/5 text-brand-200",
  sky: "from-sky-500/20 to-sky-400/5 text-sky-200",
  emerald: "from-emerald-500/20 to-emerald-400/5 text-emerald-200",
  amber: "from-amber-500/20 to-amber-400/5 text-amber-200",
};

export function StatCard({ icon: Icon, label, value, note, tone = "brand" }) {
  return (
    <div className="panel panel-hover flex items-start justify-between gap-3 p-5">
      <div>
        <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</p>
        <p className="mt-2 text-2xl font-bold text-white">
          {value === null || value === undefined ? "—" : value}
        </p>
        {note && <p className="mt-1 text-xs text-slate-500">{note}</p>}
      </div>
      {Icon && (
        <span
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br ${TONES[tone] || TONES.brand}`}
        >
          <Icon size={19} />
        </span>
      )}
    </div>
  );
}

export function ScoreRing({ score = 0, size = 104, label = "Score" }) {
  const safe = Math.max(0, Math.min(Number(score) || 0, 100));
  const radius = size / 2 - 8;
  const circumference = 2 * Math.PI * radius;
  const color = safe >= 75 ? "#34D399" : safe >= 50 ? "#FBBF24" : "#FB7185";

  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="rgba(148,163,184,0.16)"
          strokeWidth="8"
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference - (safe / 100) * circumference}
          className="transition-all duration-700"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-xl font-bold text-white">{Math.round(safe)}</span>
        <span className="text-[10px] uppercase tracking-wider text-slate-500">{label}</span>
      </div>
    </div>
  );
}

export function ProgressBar({ value = 0, className = "", tone = "brand" }) {
  const safe = Math.max(0, Math.min(Number(value) || 0, 100));
  const colors = {
    brand: "from-brand-500 to-sky-400",
    emerald: "from-emerald-500 to-teal-400",
    amber: "from-amber-500 to-orange-400",
  };
  return (
    <div className={`h-2 w-full overflow-hidden rounded-full bg-white/[0.07] ${className}`}>
      <div
        className={`h-full rounded-full bg-gradient-to-r ${colors[tone] || colors.brand} transition-all duration-700`}
        style={{ width: `${safe}%` }}
      />
    </div>
  );
}

export function SkillChip({ children, matched = true }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-medium ${
        matched
          ? "border-emerald-500/25 bg-emerald-500/10 text-emerald-200"
          : "border-rose-500/25 bg-rose-500/10 text-rose-200"
      }`}
    >
      {children}
    </span>
  );
}

const BADGE_TONES = {
  Saved: "border-slate-500/30 bg-slate-500/10 text-slate-300",
  Applied: "border-sky-500/30 bg-sky-500/10 text-sky-200",
  Assessment: "border-amber-500/30 bg-amber-500/10 text-amber-200",
  Interview: "border-brand-400/40 bg-brand-500/10 text-brand-200",
  Offer: "border-emerald-500/30 bg-emerald-500/10 text-emerald-200",
  Rejected: "border-rose-500/30 bg-rose-500/10 text-rose-200",
};

export function Badge({ children, tone }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-medium ${
        BADGE_TONES[tone] || "border-white/10 bg-white/[0.05] text-slate-300"
      }`}
    >
      {children}
    </span>
  );
}

export function Spinner({ className = "" }) {
  return <Loader2 className={`animate-spin text-brand-300 ${className}`} size={18} />;
}

export function EmptyState({ icon: Icon = Inbox, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-white/10 bg-white/[0.02] px-6 py-12 text-center">
      <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-500/10 text-brand-300">
        <Icon size={22} />
      </span>
      <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
      {description && <p className="mt-1.5 max-w-sm text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Notice({ type = "error", message, onDismiss }) {
  if (!message) return null;
  const isError = type === "error";
  const isSuccess = type === "success";
  return (
    <div
      className={`mb-4 flex items-start gap-2.5 rounded-xl border px-3.5 py-3 text-sm ${
        isError
          ? "border-rose-500/30 bg-rose-500/10 text-rose-200"
          : isSuccess
            ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
            : "border-sky-500/30 bg-sky-500/10 text-sky-200"
      }`}
    >
      {isError ? (
        <AlertTriangle size={16} className="mt-0.5 shrink-0" />
      ) : (
        <CheckCircle2 size={16} className="mt-0.5 shrink-0" />
      )}
      <span className="flex-1">{message}</span>
      {onDismiss && (
        <button type="button" onClick={onDismiss} className="text-current/70 hover:text-current">
          <X size={15} />
        </button>
      )}
    </div>
  );
}

export function Field({ label, hint, children }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

export function Modal({ open, title, description, onClose, children, footer }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-navy-950/80 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden
      />
      <div className="relative z-10 w-full max-w-lg animate-fade-up rounded-2xl border border-white/10 bg-navy-850 p-6 shadow-panel">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h3 className="text-lg font-semibold text-white">{title}</h3>
            {description && <p className="mt-1 text-sm text-slate-400">{description}</p>}
          </div>
          <button type="button" onClick={onClose} className="btn-ghost -mr-2 -mt-2 p-2">
            <X size={18} />
          </button>
        </div>
        <div className="max-h-[60vh] overflow-y-auto pr-1">{children}</div>
        {footer && <div className="mt-6 flex justify-end gap-2">{footer}</div>}
      </div>
    </div>
  );
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  tone = "danger",
  busy = false,
  onCancel,
  onConfirm,
}) {
  return (
    <Modal
      open={open}
      title={title}
      description={description}
      onClose={busy ? undefined : onCancel}
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button
            type="button"
            className={tone === "primary" ? "btn-primary" : "btn-danger"}
            onClick={onConfirm}
            disabled={busy}
          >
            {busy && <Spinner className="text-current" />}
            {confirmLabel}
          </button>
        </>
      }
    />
  );
}

export function Skeleton({ className = "" }) {
  return (
    <div
      className={`animate-pulse rounded-xl bg-white/[0.06] ${className}`}
      aria-hidden
    />
  );
}
