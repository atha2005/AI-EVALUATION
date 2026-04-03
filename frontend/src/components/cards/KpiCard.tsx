type KpiCardProps = {
  label: string;
  value: string;
  helper: string;
};

export default function KpiCard({ label, value, helper }: KpiCardProps) {
  return (
    <article className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
      <p className="text-xs uppercase tracking-[0.3em] text-slate-400">{label}</p>
      <p className="mt-4 text-4xl font-semibold text-white">{value}</p>
      <p className="mt-3 text-sm text-slate-400">{helper}</p>
    </article>
  );
}
