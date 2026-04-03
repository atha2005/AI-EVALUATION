"use client";

import { useEffect, useState } from "react";

type TrustScoreGaugeProps = {
  score: number;
};

export default function TrustScoreGauge({ score }: TrustScoreGaugeProps) {
  const boundedScore = Math.max(0, Math.min(100, score));
  const [animatedScore, setAnimatedScore] = useState(0);

  useEffect(() => {
    let frameId = 0;
    const startedAt = performance.now();

    const animate = (timestamp: number) => {
      const progress = Math.min((timestamp - startedAt) / 900, 1);
      setAnimatedScore(Math.round(boundedScore * progress));

      if (progress < 1) {
        frameId = requestAnimationFrame(animate);
      }
    };

    setAnimatedScore(0);
    frameId = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(frameId);
    };
  }, [boundedScore]);

  const circumference = 2 * Math.PI * 108;
  const strokeOffset = circumference - (animatedScore / 100) * circumference;

  return (
    <article className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
      <p className="text-xs uppercase tracking-[0.3em] text-cyan-300">
        Trust score
      </p>
      <div className="mt-6 flex flex-col items-center">
        <svg className="h-64 w-64 -rotate-90" viewBox="0 0 260 260">
          <circle
            cx="130"
            cy="130"
            fill="none"
            r="108"
            stroke="rgba(148, 163, 184, 0.16)"
            strokeWidth="18"
          />
          <circle
            cx="130"
            cy="130"
            fill="none"
            r="108"
            stroke="url(#trustScoreGradient)"
            strokeDasharray={circumference}
            strokeDashoffset={strokeOffset}
            strokeLinecap="round"
            strokeWidth="18"
          />
          <defs>
            <linearGradient id="trustScoreGradient" x1="0%" x2="100%" y1="0%" y2="0%">
              <stop offset="0%" stopColor="#22d3ee" />
              <stop offset="100%" stopColor="#0ea5e9" />
            </linearGradient>
          </defs>
        </svg>
        <div className="-mt-40 text-center">
          <p className="text-6xl font-semibold text-white">{animatedScore}</p>
          <p className="mt-3 text-sm uppercase tracking-[0.3em] text-slate-400">
            / 100 live confidence
          </p>
        </div>
      </div>
    </article>
  );
}
