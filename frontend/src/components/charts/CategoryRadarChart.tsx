type CategoryRadarChartProps = {
  items: Array<{
    label: string;
    value: number;
  }>;
};

export default function CategoryRadarChart({
  items,
}: CategoryRadarChartProps) {
  if (items.length === 0) {
    return (
      <article className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
        <p className="text-xs uppercase tracking-[0.3em] text-cyan-300">
          Category radar
        </p>
        <p className="mt-6 text-sm text-slate-400">No category data available.</p>
      </article>
    );
  }

  const size = 260;
  const center = size / 2;
  const radius = 88;

  const polygonPoints = items
    .map((item, index) => {
      const angle = (Math.PI * 2 * index) / items.length - Math.PI / 2;
      const score = Math.max(0, Math.min(1, item.value));
      const x = center + Math.cos(angle) * radius * score;
      const y = center + Math.sin(angle) * radius * score;
      return `${x},${y}`;
    })
    .join(" ");

  const spokes = items.map((item, index) => {
    const angle = (Math.PI * 2 * index) / items.length - Math.PI / 2;
    const x = center + Math.cos(angle) * radius;
    const y = center + Math.sin(angle) * radius;

    return {
      label: item.label,
      lineEnd: `${x},${y}`,
      textX: center + Math.cos(angle) * (radius + 28),
      textY: center + Math.sin(angle) * (radius + 28),
    };
  });

  return (
    <article className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
      <p className="text-xs uppercase tracking-[0.3em] text-cyan-300">
        Category radar
      </p>
      <div className="mt-6 overflow-x-auto">
        <svg className="mx-auto h-[320px] w-full max-w-[360px]" viewBox="0 0 260 260">
          {[0.25, 0.5, 0.75, 1].map((level) => (
            <circle
              key={level}
              cx={center}
              cy={center}
              fill="none"
              r={radius * level}
              stroke="rgba(148, 163, 184, 0.16)"
            />
          ))}
          {spokes.map((spoke) => (
            <g key={spoke.label}>
              <line
                stroke="rgba(148, 163, 184, 0.16)"
                x1={center}
                x2={spoke.lineEnd.split(",")[0]}
                y1={center}
                y2={spoke.lineEnd.split(",")[1]}
              />
              <text
                fill="#cbd5e1"
                fontSize="10"
                textAnchor="middle"
                x={spoke.textX}
                y={spoke.textY}
              >
                {spoke.label}
              </text>
            </g>
          ))}
          <polygon
            fill="rgba(34, 211, 238, 0.18)"
            points={polygonPoints}
            stroke="#22d3ee"
            strokeWidth="2"
          />
        </svg>
      </div>
    </article>
  );
}
