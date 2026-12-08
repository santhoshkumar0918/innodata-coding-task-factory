"use client";

import { GateResult, TaskSummary } from "@/lib/api";

export function PipelineFunnelVisual({
  proposed,
  rejected,
  authored,
  stage6,
}: {
  proposed: number;
  rejected: number;
  authored: number;
  stage6: number;
}) {
  const steps = [
    {
      label: "1. Proposed",
      count: proposed,
      pct: 100,
      color: "bg-[#E5E2DC] text-[#1D222B]",
      bar: "bg-[#E5E2DC]",
      note: "AST-seeded specs",
    },
    {
      label: "2. Guard-Filtered",
      count: rejected,
      pct: Math.max(12, Math.round((rejected / Math.max(1, proposed)) * 100)),
      color: "bg-rose-500/20 text-rose-300 border border-rose-400/35",
      bar: "bg-rose-400",
      note: "Rejected (G8 dupes)",
    },
    {
      label: "3. Authored",
      count: authored,
      pct: Math.max(20, Math.round((authored / Math.max(1, proposed)) * 100)),
      color: "bg-sky-500/20 text-sky-300 border border-sky-400/35",
      bar: "bg-sky-400",
      note: "Specs + tests + patches",
    },
    {
      label: "4. Stage-6 Harbor",
      count: stage6,
      pct: Math.max(18, Math.round((stage6 / Math.max(1, proposed)) * 100)),
      color: "bg-[#FACC15] text-[#1D222B]",
      bar: "bg-[#FACC15]",
      note: "1 per change bucket",
    },
  ];

  return (
    <div className="rounded-xl bg-[#11141A] border border-white/10 p-4 space-y-3">
      <div className="flex items-center justify-between text-xs font-mono">
        <span className="font-bold text-[#FACC15]">
          TASK SELECTION FUNNEL (FAIL-CLOSED FILTERING)
        </span>
        <span className="text-[#E5E2DC]/65">
          {proposed} candidates → {stage6} verified packages
        </span>
      </div>

      <div className="grid sm:grid-cols-4 gap-3 items-end">
        {steps.map((s) => (
          <div
            key={s.label}
            className="rounded-xl bg-[#151920] border border-white/10 p-3 space-y-2"
          >
            <div className="flex items-center justify-between text-[11px] font-mono">
              <span className="text-[#E5E2DC]/80">{s.label}</span>
              <span className={`px-2 py-0.5 rounded font-bold ${s.color}`}>
                {s.count}
              </span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-white/10 overflow-hidden">
              <div
                className={`h-full rounded-full ${s.bar}`}
                style={{ width: `${s.pct}%` }}
              />
            </div>
            <div className="text-[11px] text-[#E5E2DC]/65">{s.note}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function Fail2PassDonutRow({
  p2pCount,
  f2pTotal,
  nopF2pPassed,
  oracleF2pPassed,
  mutationGate,
}: {
  p2pCount: number;
  f2pTotal: number;
  nopF2pPassed: number;
  oracleF2pPassed: number;
  mutationGate?: GateResult;
}) {
  const m = (mutationGate?.metrics ?? {}) as Record<string, unknown>;
  const mutKilled = typeof m.killed === "number" ? m.killed : 0;
  const mutTotal = typeof m.total === "number" && m.total > 0 ? m.total : 15;
  const mutPct = Math.round((mutKilled / mutTotal) * 100);

  const nopPct = f2pTotal > 0 ? Math.round((nopF2pPassed / f2pTotal) * 100) : 0;
  const oraPct = f2pTotal > 0 ? Math.round((oracleF2pPassed / f2pTotal) * 100) : 100;

  const charts = [
    {
      title: "Before Patch (nop)",
      value: `${nopF2pPassed}/${f2pTotal}`,
      sub: `${p2pCount} P2P pass`,
      pct: nopPct,
      ring: "#FB7185",
      badge: "Expected 0.0",
    },
    {
      title: "After Patch (oracle)",
      value: `${oracleF2pPassed}/${f2pTotal}`,
      sub: `${p2pCount} P2P pass`,
      pct: oraPct,
      ring: "#34D399",
      badge: "Verified 1.0",
    },
    {
      title: "G3 AST Mutation",
      value: `${mutPct}%`,
      sub: `${mutKilled}/${mutTotal} killed`,
      pct: mutPct,
      ring: mutPct >= 70 ? "#34D399" : "#FACC15",
      badge: "7-Op Mutator",
    },
  ];

  const r = 28;
  const c = 2 * Math.PI * r;

  return (
    <div className="grid sm:grid-cols-3 gap-3">
      {charts.map((ch) => {
        const dashOffset = c - (ch.pct / 100) * c;
        return (
          <div
            key={ch.title}
            className="rounded-xl bg-[#151920] border border-white/10 p-3.5 flex items-center gap-3.5"
          >
            <svg width="72" height="72" viewBox="0 0 72 72" className="shrink-0 -rotate-90">
              <circle
                cx="36"
                cy="36"
                r={r}
                fill="none"
                stroke="rgba(255,255,255,0.1)"
                strokeWidth="7"
              />
              <circle
                cx="36"
                cy="36"
                r={r}
                fill="none"
                stroke={ch.ring}
                strokeWidth="7"
                strokeLinecap="round"
                strokeDasharray={c}
                strokeDashoffset={dashOffset}
              />
            </svg>
            <div className="min-w-0 space-y-0.5">
              <div className="text-[11px] font-mono text-[#E5E2DC]/70 truncate">
                {ch.title}
              </div>
              <div className="font-display text-xl font-bold text-white">
                {ch.value}
              </div>
              <div className="text-[11px] font-mono text-[#E5E2DC]/65">
                {ch.sub} · <span className="text-[#FACC15]">{ch.badge}</span>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function MutationComparisonChart({
  tasks,
  selectedSlug,
  onSelect,
}: {
  tasks: TaskSummary[];
  selectedSlug: string;
  onSelect: (slug: string) => void;
}) {
  return (
    <div className="rounded-xl bg-[#11141A] border border-white/10 p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
        <span className="font-bold text-[#FACC15]">
          CROSS-TASK BENCHMARK COMPARISON (G3 MUTATION KILL % · ALL 5 BUCKETS)
        </span>
        <span className="text-[#E5E2DC]/65">70% reference line marked</span>
      </div>

      <div className="space-y-2.5 relative">
        {tasks.map((t) => {
          const m = (t.gates["G3_mutation"]?.metrics ?? {}) as Record<string, unknown>;
          const killed = typeof m.killed === "number" ? m.killed : 0;
          const total = typeof m.total === "number" && m.total > 0 ? m.total : 15;
          const pct = Math.round((killed / total) * 100);
          const selected = t.slug === selectedSlug;
          return (
            <button
              key={t.slug}
              onClick={() => onSelect(t.slug)}
              className={`w-full text-left rounded-lg px-3 py-2 border transition-colors ${
                selected
                  ? "bg-[#FACC15]/10 border-[#FACC15]/50"
                  : "bg-[#151920] border-white/5 hover:border-white/20"
              }`}
            >
              <div className="flex items-center justify-between text-xs font-mono mb-1.5 gap-2">
                <span className={`truncate ${selected ? "text-[#FACC15] font-bold" : "text-white"}`}>
                  {t.slug} <span className="text-[#E5E2DC]/55">({t.bucket})</span>
                </span>
                <span className="shrink-0 font-bold text-[#E5E2DC]">
                  {pct}% ({killed}/{total})
                </span>
              </div>
              <div className="relative h-2.5 w-full rounded-full bg-white/10 overflow-hidden">
                <div
                  className={`h-full rounded-full ${
                    pct >= 70 ? "bg-emerald-400" : "bg-[#FACC15]"
                  }`}
                  style={{ width: `${pct}%` }}
                />
                <div
                  className="absolute top-0 bottom-0 w-0.5 bg-white/60"
                  style={{ left: "70%" }}
                  title="70% mutation threshold"
                />
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
