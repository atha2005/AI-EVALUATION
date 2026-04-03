"use client";

type MetricPoint = {
  label: string;
  timestamp: number;
  value: number;
  isBaseline: boolean;
  isRegression: boolean;
  isCurrent: boolean;
  driftSeverity: string;
};

type MetricSeries = {
  label: string;
  color: string;
  points: MetricPoint[];
};

type MetricTimeSeriesProps = {
  title: string;
  subtitle: string;
  unit: string;
  series: MetricSeries[];
};

const width = 920;
const height = 300;
const padding = {
  top: 24,
  right: 28,
  bottom: 44,
  left: 52,
};

function buildPath(
  points: MetricPoint[],
  minX: number,
  maxX: number,
  minY: number,
  maxY: number,
) {
  return points
    .map((point, index) => {
      const x =
        padding.left +
        ((point.timestamp - minX) / Math.max(maxX - minX, 1)) *
          (width - padding.left - padding.right);
      const y =
        height -
        padding.bottom -
        ((point.value - minY) / Math.max(maxY - minY, 1)) *
          (height - padding.top - padding.bottom);

      return `${index === 0 ? "M" : "L"} ${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(" ");
}

function getX(
  timestamp: number,
  minX: number,
  maxX: number,
) {
  return (
    padding.left +
    ((timestamp - minX) / Math.max(maxX - minX, 1)) *
      (width - padding.left - padding.right)
  );
}

function getY(value: number, minY: number, maxY: number) {
  return (
    height -
    padding.bottom -
    ((value - minY) / Math.max(maxY - minY, 1)) *
      (height - padding.top - padding.bottom)
  );
}

function formatValue(value: number, unit: string) {
  return unit === "ms" ? `${Math.round(value)} ms` : `${value.toFixed(1)}%`;
}

function getDriftFill(severity: string) {
  if (severity === "high") {
    return "rgba(248, 113, 113, 0.12)";
  }

  if (severity === "medium") {
    return "rgba(251, 191, 36, 0.12)";
  }

  if (severity === "low") {
    return "rgba(34, 197, 94, 0.10)";
  }

  return "transparent";
}

export default function MetricTimeSeries({
  title,
  subtitle,
  unit,
  series,
}: MetricTimeSeriesProps) {
  const filteredSeries = series.filter((item) => item.points.length > 0);
  const allPoints = filteredSeries.flatMap((item) => item.points);

  if (allPoints.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-10 text-center text-sm text-slate-400">
        No time-series data is available for this metric yet.
      </div>
    );
  }

  const timestamps = allPoints.map((point) => point.timestamp);
  const values = allPoints.map((point) => point.value);
  const minX = Math.min(...timestamps);
  const maxX = Math.max(...timestamps);
  const minY = Math.min(...values);
  const maxY = Math.max(...values);
  const yTicks = Array.from({ length: 4 }, (_, index) =>
    minY + ((maxY - minY) / 3) * index,
  );
  const currentPoints = allPoints.filter(
    (point) => point.isCurrent && point.driftSeverity !== "none",
  );

  return (
    <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
      <div className="flex flex-col gap-3 border-b border-white/10 pb-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            {title}
          </p>
          <p className="mt-2 text-sm text-slate-400">{subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-3 text-xs uppercase tracking-[0.24em] text-slate-500">
          {filteredSeries.map((item) => (
            <span key={item.label} className="inline-flex items-center gap-2">
              <span
                className="h-3 w-3 rounded-full"
                style={{ backgroundColor: item.color }}
              />
              {item.label}
            </span>
          ))}
        </div>
      </div>

      <div className="mt-5 overflow-x-auto">
        <svg
          className="min-w-[760px]"
          height={height}
          viewBox={`0 0 ${width} ${height}`}
          width={width}
        >
          {yTicks.map((tick) => {
            const y = getY(tick, minY, maxY);

            return (
              <g key={tick}>
                <line
                  stroke="rgba(255,255,255,0.08)"
                  strokeDasharray="4 6"
                  x1={padding.left}
                  x2={width - padding.right}
                  y1={y}
                  y2={y}
                />
                <text
                  fill="rgba(148,163,184,0.8)"
                  fontSize="11"
                  textAnchor="end"
                  x={padding.left - 10}
                  y={y + 4}
                >
                  {formatValue(tick, unit)}
                </text>
              </g>
            );
          })}

          {currentPoints.map((point) => {
            const x = getX(point.timestamp, minX, maxX);

            return (
              <rect
                key={`${point.label}-${point.timestamp}`}
                fill={getDriftFill(point.driftSeverity)}
                height={height - padding.top - padding.bottom}
                rx="12"
                width="26"
                x={x - 13}
                y={padding.top}
              />
            );
          })}

          {filteredSeries.map((item) => (
            <path
              key={item.label}
              d={buildPath(item.points, minX, maxX, minY, maxY)}
              fill="none"
              stroke={item.color}
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="3"
            />
          ))}

          {filteredSeries.flatMap((item) =>
            item.points.map((point) => {
              const x = getX(point.timestamp, minX, maxX);
              const y = getY(point.value, minY, maxY);

              if (point.isRegression) {
                return (
                  <polygon
                    key={`${item.label}-${point.timestamp}-regression`}
                    fill={item.color}
                    points={`${x},${y - 7} ${x + 7},${y} ${x},${y + 7} ${x - 7},${y}`}
                    stroke="white"
                    strokeWidth="1.5"
                  />
                );
              }

              return (
                <circle
                  key={`${item.label}-${point.timestamp}`}
                  cx={x}
                  cy={y}
                  fill={point.isBaseline ? "transparent" : item.color}
                  r={point.isCurrent ? 6 : 4}
                  stroke={item.color}
                  strokeWidth={point.isBaseline ? 3 : 1.5}
                />
              );
            }),
          )}

          {allPoints.map((point) => {
            const x = getX(point.timestamp, minX, maxX);

            return (
              <text
                key={`${point.timestamp}-label`}
                fill="rgba(148,163,184,0.85)"
                fontSize="11"
                textAnchor="middle"
                x={x}
                y={height - 16}
              >
                {point.label}
              </text>
            );
          })}
        </svg>
      </div>
    </section>
  );
}
