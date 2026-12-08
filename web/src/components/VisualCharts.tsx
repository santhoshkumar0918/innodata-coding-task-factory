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
          TASK SELECTION PIPELINE FLOWCHART (FAIL-CLOSED FILTERING)
        </span>
        <span className="text-[#E5E2DC]/65">
          {proposed} candidates → {stage6} verified packages
        </span>
      </div>

      <div className="overflow-x-auto pb-1">
        <svg
          viewBox="0 0 820 112"
          className="w-full min-w-[640px] h-[112px]"
          role="img"
          aria-label="Task selection pipeline flowchart"
        >
          <defs>
            <marker
              id="f2p-arrow"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#FACC15" fillOpacity="0.65" />
            </marker>
            <marker
              id="f2p-arrow-rose"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#FB7185" fillOpacity="0.75" />
            </marker>
          </defs>

          {/* Connecting edges */}
          <line x1="145" y1="36" x2="188" y2="36" stroke="#FACC15" strokeOpacity="0.55" strokeWidth="1.5" markerEnd="url(#f2p-arrow)" />
          <line x1="335" y1="36" x2="378" y2="36" stroke="#FACC15" strokeOpacity="0.55" strokeWidth="1.5" markerEnd="url(#f2p-arrow)" />
          {/* Guard rejection branch down */}
          <path d="M 452 58 L 452 72 L 452 76" stroke="#FB7185" strokeOpacity="0.65" strokeWidth="1.5" strokeDasharray="3 3" markerEnd="url(#f2p-arrow-rose)" />
          <line x1="525" y1="36" x2="568" y2="36" stroke="#FACC15" strokeOpacity="0.55" strokeWidth="1.5" markerEnd="url(#f2p-arrow)" />
          <line x1="695" y1="36" x2="725" y2="36" stroke="#34D399" strokeOpacity="0.75" strokeWidth="1.5" markerEnd="url(#f2p-arrow)" />

          {/* Node 1: AST Repo Map */}
          <g>
            <rect x="8" y="14" width="136" height="44" rx="8" fill="#151920" stroke="rgba(255,255,255,0.16)" />
            <text x="76" y="32" textAnchor="middle" fill="#E5E2DC" fontSize="10" fontFamily="monospace" fontWeight="700">1. AST Repo Map</text>
            <text x="76" y="48" textAnchor="middle" fill="#9CA3AF" fontSize="9.5" fontFamily="monospace">17 files · 367 syms</text>
          </g>

          {/* Node 2: Proposed Specs */}
          <g>
            <rect x="192" y="14" width="142" height="44" rx="8" fill="#151920" stroke="rgba(255,255,255,0.22)" />
            <text x="263" y="32" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontFamily="monospace" fontWeight="700">2. Feature Propose</text>
            <text x="263" y="48" textAnchor="middle" fill="#FACC15" fontSize="9.5" fontFamily="monospace">{proposed} candidate specs</text>
          </g>

          {/* Node 3: Pre-Author Guards */}
          <g>
            <rect x="382" y="14" width="142" height="44" rx="8" fill="#151920" stroke="rgba(56,189,248,0.4)" />
            <text x="453" y="32" textAnchor="middle" fill="#7DD3FC" fontSize="10" fontFamily="monospace" fontWeight="700">3. G8 Bucket Guard</text>
            <text x="453" y="48" textAnchor="middle" fill="#E5E2DC" fontSize="9.5" fontFamily="monospace">{proposed - rejected} unique pass</text>
          </g>

          {/* Rejection branch node */}
          <g>
            <rect x="382" y="78" width="142" height="28" rx="6" fill="rgba(244,63,94,0.12)" stroke="rgba(251,113,133,0.45)" />
            <text x="453" y="96" textAnchor="middle" fill="#FDA4AF" fontSize="9.5" fontFamily="monospace" fontWeight="700">✕ {rejected} Dupes Blocked</text>
          </g>

          {/* Node 4: Auto-Author */}
          <g>
            <rect x="572" y="14" width="122" height="44" rx="8" fill="#151920" stroke="rgba(56,189,248,0.45)" />
            <text x="633" y="32" textAnchor="middle" fill="#38BDF8" fontSize="10" fontFamily="monospace" fontWeight="700">4. Auto-Author</text>
            <text x="633" y="48" textAnchor="middle" fill="#E5E2DC" fontSize="9.5" fontFamily="monospace">{authored} authored pkgs</text>
          </g>

          {/* Node 5: Stage-6 Docker */}
          <g>
            <rect x="729" y="10" width="84" height="52" rx="9" fill="rgba(250,204,21,0.12)" stroke="#FACC15" strokeWidth="1.5" />
            <text x="771" y="31" textAnchor="middle" fill="#FACC15" fontSize="10" fontFamily="monospace" fontWeight="700">5. Stage-6</text>
            <text x="771" y="48" textAnchor="middle" fill="#34D399" fontSize="10.5" fontFamily="monospace" fontWeight="700">{stage6} Verified</text>
          </g>
        </svg>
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
  loading = false,
  modeLabel = "Baseline Recorded Evidence",
}: {
  p2pCount: number;
  f2pTotal: number;
  nopF2pPassed: number;
  oracleF2pPassed: number;
  mutationGate?: GateResult;
  loading?: boolean;
  modeLabel?: string;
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
    <div className="space-y-2">
      <div className="flex items-center justify-between text-[11px] font-mono">
        <span className="text-[#E5E2DC]/65 uppercase tracking-wider">
          Verification Telemetry Gauges
        </span>
        <span
          className={`px-2 py-0.5 rounded border ${
            loading
              ? "bg-[#FACC15]/15 border-[#FACC15]/40 text-[#FACC15] animate-pulse"
              : modeLabel.toLowerCase().includes("live")
                ? "bg-emerald-500/15 border-emerald-400/40 text-emerald-300"
                : "bg-white/5 border-white/15 text-[#E5E2DC]/75"
          }`}
        >
          {loading ? "Updating telemetry..." : modeLabel}
        </span>
      </div>
      <div className="grid sm:grid-cols-3 gap-3">
        {charts.map((ch) => {
          const dashOffset = c - (ch.pct / 100) * c;
          return (
            <div
              key={ch.title}
              className={`rounded-xl bg-[#151920] border p-3.5 flex items-center gap-3.5 transition-all ${
                loading
                  ? "border-[#FACC15]/35 animate-pulse"
                  : "border-white/10"
              }`}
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
                  stroke={loading ? "#FACC15" : ch.ring}
                  strokeWidth="7"
                  strokeLinecap="round"
                  strokeDasharray={c}
                  strokeDashoffset={loading ? c * 0.65 : dashOffset}
                  className="transition-all duration-500"
                />
              </svg>
              <div className="min-w-0 space-y-0.5">
                <div className="text-[11px] font-mono text-[#E5E2DC]/70 truncate">
                  {ch.title}
                </div>
                <div className="font-display text-xl font-bold text-white">
                  {loading ? "···" : ch.value}
                </div>
                <div className="text-[11px] font-mono text-[#E5E2DC]/65">
                  {loading ? "Awaiting container stdout" : ch.sub}
                  {!loading && (
                    <>
                      {" "}
                      · <span className="text-[#FACC15]">{ch.badge}</span>
                    </>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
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

const HARD_GATE_KEYS = new Set([
  "G1_nop",
  "G2_oracle",
  "G5_flakiness",
  "G6_hygiene",
  "G7_behavioral",
]);

const HEATMAP_COLUMNS: Array<{ key: string; short: string; label: string }> = [
  { key: "G1_nop", short: "G1", label: "nop 0.0" },
  { key: "G2_oracle", short: "G2", label: "oracle 1.0" },
  { key: "G3_mutation", short: "G3", label: "Mutation %" },
  { key: "G4_spec_alignment", short: "G4", label: "Spec Align" },
  { key: "G5_flakiness", short: "G5", label: "3x Stability" },
  { key: "G6_hygiene", short: "G6", label: "Hygiene" },
  { key: "G7_behavioral", short: "G7", label: "Behavior" },
  { key: "G8b_solvability", short: "G8b", label: "Solvable" },
  { key: "G8c_alt_solution", short: "G8c", label: "Alt-Patch" },
];

export function BenchmarkHeatmapMatrix({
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
          BENCHMARK GATE HEATMAP (5 TASKS × 9 QUALITY GATES)
        </span>
        <span className="text-[#E5E2DC]/65">Click any row to inspect package</span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse font-mono text-xs min-w-[600px]">
          <thead>
            <tr className="border-b border-white/10 text-[11px] text-[#E5E2DC]/65">
              <th className="py-2 pr-3 font-medium">Task Slug</th>
              {HEATMAP_COLUMNS.map((col) => (
                <th key={col.key} className="py-2 px-1.5 text-center font-medium" title={col.label}>
                  {col.short}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {tasks.map((t) => {
              const selected = t.slug === selectedSlug;
              return (
                <tr
                  key={t.slug}
                  onClick={() => onSelect(t.slug)}
                  className={`cursor-pointer transition-colors ${
                    selected ? "bg-[#FACC15]/10" : "hover:bg-white/5"
                  }`}
                >
                  <td className="py-2 pr-3">
                    <div className={`font-semibold truncate max-w-[210px] ${selected ? "text-[#FACC15]" : "text-white"}`}>
                      {t.slug}
                    </div>
                    <div className="text-[10px] text-[#E5E2DC]/50">{t.bucket}</div>
                  </td>
                  {HEATMAP_COLUMNS.map((col) => {
                    const g = t.gates[col.key];
                    const passed = Boolean(g?.passed);
                    const metrics = (g?.metrics ?? {}) as Record<string, unknown>;
                    let text = passed ? "PASS" : "FAIL";
                    let tone = passed
                      ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/35"
                      : "bg-rose-500/15 text-rose-300 border-rose-400/35";

                    if (col.key === "G3_mutation" && typeof metrics.killed === "number") {
                      const tot = typeof metrics.total === "number" && metrics.total > 0 ? metrics.total : 15;
                      const pct = Math.round((metrics.killed / tot) * 100);
                      text = `${pct}%`;
                      tone =
                        pct >= 70
                          ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/35"
                          : pct >= 50
                            ? "bg-[#FACC15]/15 text-[#FACC15] border-[#FACC15]/40"
                            : "bg-rose-500/15 text-rose-300 border-rose-400/35";
                    } else if (!g) {
                      text = "—";
                      tone = "bg-white/5 text-[#E5E2DC]/40 border-white/10";
                    } else if (!passed && !HARD_GATE_KEYS.has(col.key)) {
                      text = "WARN";
                      tone = "bg-[#FACC15]/15 text-[#FACC15] border-[#FACC15]/35";
                    }

                    return (
                      <td key={col.key} className="py-1.5 px-1 text-center">
                        <span
                          title={`${t.slug} · ${col.label}: ${g?.detail ?? "not recorded"}`}
                          className={`inline-block min-w-[42px] px-1.5 py-0.5 rounded border text-[10px] font-bold ${tone}`}
                        >
                          {text}
                        </span>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
