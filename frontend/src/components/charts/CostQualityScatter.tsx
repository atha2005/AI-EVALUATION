"use client";

type ScatterPoint = {
  label: string;
  modelName: string;
  x: number;
  y: number;
  color: string;
  highlighted: boolean;
};

type CostQualityScatterProps = {
  points: ScatterPoint[];
};

const width = 860;
const height = 320;
const padding = {
  top: 24,
  right: 28,
  bottom: 42,
  left: 52,
};

function scale(value: number, min: number, max: number, start: number, end: number) {
  return start + ((value - min) / Math.max(max - min, 1)) * (end - start);
}

export default function CostQualityScatter({ points }: CostQualityScatterProps) {
  if (points.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-10 text-center text-sm text-slate-400">
        No comparison points are available for the scatter view.
      </div>
    );
  }

  const xValues = points.map((point) => point.x);
  const yValues = points.map((point) => point.y);
  const minX = Math.min(...xValues);
  const maxX = Math.max(...xValues);
  const minY = Math.min(...yValues);
  const maxY = Math.max(...yValues);

  return (
    <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
      <div className="border-b border-white/10 pb-4">
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Cost vs quality
        </p>
        <p className="mt-2 text-sm text-slate-400">
          Backend-provided quality metrics against recorded cost or latency proxy.
        </p>
      </div>

      <div className="mt-5 overflow-x-auto">
        <svg
          className="min-w-[720px]"
          height={height}
          viewBox={`0 0 ${width} ${height}`}
          width={width}
        >
          <line
            stroke="rgba(255,255,255,0.12)"
            x1={padding.left}
            x2={width - padding.right}
            y1={height - padding.bottom}
            y2={height - padding.bottom}
          />
          <line
            stroke="rgba(255,255,255,0.12)"
            x1={padding.left}
            x2={padding.left}
            y1={padding.top}
            y2={height - padding.bottom}
          />

          {points.map((point) => {
            const x = scale(
              point.x,
              minX,
              maxX,
              padding.left,
              width - padding.right,
            );
            const y = scale(
              point.y,
              minY,
              maxY,
              height - padding.bottom,
              padding.top,
            );

            return (
              <g key={`${point.modelName}-${point.label}`}>
                <circle
                  cx={x}
                  cy={y}
                  fill={point.color}
                  opacity={point.highlighted ? 1 : 0.65}
                  r={point.highlighted ? 7 : 5}
                  stroke="white"
                  strokeWidth={point.highlighted ? 2 : 1}
                />
                {point.highlighted ? (
                  <text
                    fill="white"
                    fontSize="11"
                    textAnchor="middle"
                    x={x}
                    y={y - 12}
                  >
                    {point.modelName}
                  </text>
                ) : null}
              </g>
            );
          })}

          <text
            fill="rgba(148,163,184,0.85)"
            fontSize="11"
            textAnchor="middle"
            x={width / 2}
            y={height - 10}
          >
            Cost / latency proxy
          </text>
          <text
            fill="rgba(148,163,184,0.85)"
            fontSize="11"
            textAnchor="middle"
            transform={`translate(14 ${height / 2}) rotate(-90)`}
          >
            Trust score
          </text>
        </svg>
      </div>
    </section>
  );
}
