"use client";

import { useEffect, useState } from "react";
import {
  API_BASE,
  GateResult,
  getHarborJob,
  getHealth,
  getRunOverview,
  getTaskDetail,
  getTaskDownloadUrl,
  HarborJob,
  HealthStatus,
  proposeFeature,
  ProposeResponse,
  runLiveHygiene,
  RunOverview,
  startHarborJob,
  TaskDetail,
} from "@/lib/api";

type InspectorTab = "spec" | "diff" | "gates" | "runner" | "propose";

function GateBadge({
  passed,
  label,
  diagnostic = false,
}: {
  passed?: boolean;
  label: string;
  diagnostic?: boolean;
}) {
  if (passed === undefined) {
    return (
      <span className="inline-flex items-center rounded px-2 py-0.5 text-[11px] font-mono bg-slate-800/80 text-slate-400 border border-slate-700/60">
        {label}
      </span>
    );
  }
  const style = passed
    ? "bg-emerald-500/12 text-emerald-300 border-emerald-500/35"
    : diagnostic
    ? "bg-amber-500/12 text-amber-300 border-amber-500/35"
    : "bg-rose-500/12 text-rose-300 border-rose-500/35";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-mono border ${style}`}
    >
      <span>{passed ? "✓" : diagnostic ? "!" : "✕"}</span>
      <span>{label}</span>
    </span>
  );
}

function MutationMeter({ gate }: { gate?: GateResult }) {
  const m = (gate?.metrics ?? {}) as Record<string, unknown>;
  const killed = typeof m.killed === "number" ? m.killed : 0;
  const total = typeof m.total === "number" && m.total > 0 ? m.total : 15;
  const pct = Math.round((killed / total) * 100);

  return (
    <div className="flex items-center gap-2">
      <div className="flex gap-0.5" aria-label={`${killed} of ${total} mutants killed`}>
        {Array.from({ length: total }).map((_, idx) => (
          <span
            key={idx}
            className={`h-3 w-1 rounded-[1px] ${
              idx < killed
                ? gate?.passed
                  ? "bg-emerald-400"
                  : "bg-amber-400"
                : "bg-slate-800"
            }`}
          />
        ))}
      </div>
      <span
        className={`text-xs font-mono ${
          gate?.passed ? "text-emerald-300" : "text-amber-300"
        }`}
      >
        {pct}% ({killed}/{total})
      </span>
    </div>
  );
}

export default function Home() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [run, setRun] = useState<RunOverview | null>(null);
  const [selectedSlug, setSelectedSlug] = useState<string>("");
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const [tab, setTab] = useState<InspectorTab>("spec");

  const [hygieneResult, setHygieneResult] = useState<GateResult | null>(null);
  const [hygieneError, setHygieneError] = useState<string>("");
  const [harborJob, setHarborJob] = useState<HarborJob | null>(null);
  const [harborError, setHarborError] = useState<string>("");
  const [copiedCmd, setCopiedCmd] = useState<string>("");

  const [idea, setIdea] = useState(
    "Add strict envvar prefix validation for Click options"
  );
  const [bucket, setBucket] = useState("validation_semantics");
  const [targetModule, setTargetModule] = useState("src/click/core.py");
  const [proposeOut, setProposeOut] = useState<ProposeResponse | null>(null);
  const [proposeBusy, setProposeBusy] = useState(false);

  useEffect(() => {
    (async () => {
      const [h, r] = await Promise.all([getHealth(), getRunOverview()]);
      setHealth(h);
      setRun(r.data);
      if (r.data.tasks.length > 0) {
        setSelectedSlug(r.data.tasks[0].slug);
      }
    })();
  }, []);

  useEffect(() => {
    if (!selectedSlug) return;
    setHygieneResult(null);
    setHygieneError("");
    setHarborJob(null);
    setHarborError("");
    getTaskDetail(selectedSlug).then(setDetail).catch(console.error);
  }, [selectedSlug]);

  useEffect(() => {
    if (!harborJob || !["queued", "running"].includes(harborJob.status)) return;
    const timer = setInterval(async () => {
      try {
        const updated = await getHarborJob(harborJob.job_id);
        setHarborJob(updated);
      } catch {
        clearInterval(timer);
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [harborJob]);

  async function handleRunHygiene() {
    if (!selectedSlug) return;
    setHygieneError("");
    try {
      const res = await runLiveHygiene(selectedSlug);
      setHygieneResult(res);
    } catch (err) {
      setHygieneError(
        err instanceof Error ? err.message : "Hygiene check failed"
      );
    }
  }

  async function handleStartHarbor(agent: "nop" | "oracle") {
    if (!selectedSlug) return;
    setHarborError("");
    setHarborJob(null);
    try {
      const job = await startHarborJob(selectedSlug, agent);
      setHarborJob(job);
    } catch (err) {
      setHarborError(
        err instanceof Error ? err.message : "Harbor job could not start"
      );
    }
  }

  async function handlePropose(e: React.FormEvent) {
    e.preventDefault();
    setProposeBusy(true);
    try {
      const res = await proposeFeature({ idea, bucket, module: targetModule });
      setProposeOut(res);
    } finally {
      setProposeBusy(false);
    }
  }

  function copyCommand(cmd: string) {
    navigator.clipboard?.writeText(cmd);
    setCopiedCmd(cmd);
    setTimeout(() => setCopiedCmd(""), 2000);
  }

  const selectedTask = run?.tasks.find((t) => t.slug === selectedSlug);
  const selectedG3 = selectedTask?.gates["G3_mutation"];
  const selectedNop = selectedTask?.gates["G1_nop"];
  const selectedOracle = selectedTask?.gates["G2_oracle"];
  const survivingMutants =
    ((selectedG3?.metrics as Record<string, unknown> | undefined)?.surviving as
      | Array<Record<string, unknown>>
      | undefined) ?? [];

  return (
    <div className="min-h-screen text-slate-100">
      {/* Top Instrument Bar */}
      <header className="sticky top-0 z-30 border-b border-[#223042] bg-[#0B1117]/90 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-md bg-sky-500/15 border border-sky-400/40 flex items-center justify-center font-mono text-xs font-bold text-sky-300">
              f2p
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base sm:text-lg font-semibold tracking-tight text-white">
                  fail2pass Verification Workbench
                </h1>
                <span className="hidden sm:inline-block rounded-full px-2 py-0.5 text-[11px] font-mono bg-slate-800 text-sky-300 border border-[#223042]">
                  Track 1 · Harbor 0.25.x
                </span>
              </div>
              <p className="text-xs font-mono text-slate-400">
                pallets/click@8.5.1 · base{" "}
                {run?.base_commit.slice(0, 8) || "cf19179e"} · 0 manual task
                edits
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
            <span
              title={`API endpoint: ${API_BASE}`}
              className={`px-2.5 py-1 rounded border ${
                health?.live_backend
                  ? "bg-emerald-500/10 border-emerald-500/35 text-emerald-300"
                  : "bg-amber-500/10 border-amber-500/35 text-amber-300"
              }`}
            >
              {health?.live_backend
                ? "● Live FastAPI Connected"
                : "● Snapshot Mode (runs/submission_5)"}
            </span>
            <span
              className={`px-2.5 py-1 rounded border ${
                health?.docker_available && health?.harbor_available
                  ? "bg-emerald-500/10 border-emerald-500/35 text-emerald-300"
                  : "bg-slate-900 border-[#223042] text-slate-300"
              }`}
            >
              {health?.docker_available && health?.harbor_available
                ? "Docker + Harbor Live"
                : "Harbor CLI Ready"}
            </span>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        {/* Hero Thesis & Pipeline Funnel */}
        <section className="rounded-xl border border-[#223042] bg-[#111923] p-5 space-y-4">
          <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
            <div className="space-y-1 max-w-2xl">
              <p className="text-xs font-mono uppercase tracking-wider text-sky-300">
                Automated New-Feature Benchmark Factory
              </p>
              <h2 className="text-xl sm:text-2xl font-semibold text-white tracking-tight">
                From unmodified repository to 5 Docker-validated Harbor tasks
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed">
                Every candidate must pass{" "}
                <span className="text-emerald-300 font-medium">
                  7 hard blocking gates
                </span>{" "}
                (baseline, Harbor <code className="text-sky-300">nop 0.0</code>,{" "}
                <code className="text-sky-300">oracle 1.0</code>, 3× repeat,
                hygiene, upstream novelty, 5-bucket diversity).{" "}
                <span className="text-amber-300 font-medium">
                  4 scored diagnostic gates
                </span>{" "}
                (7-op AST mutation, LLM spec judge, solvability, alt-solution)
                are logged transparently in evidence.
              </p>
            </div>

            {/* Funnel Strip */}
            <div className="grid grid-cols-4 gap-2 shrink-0">
              {[
                { label: "Proposed", val: run?.funnel.proposed ?? 20, cls: "text-slate-100" },
                { label: "Guard-Rej", val: run?.funnel.rejected_guards ?? 4, cls: "text-rose-300" },
                { label: "Authored", val: run?.funnel.authored ?? 17, cls: "text-sky-300" },
                { label: "Stage-6", val: run?.funnel.stage6_tasks ?? 5, cls: "text-emerald-300" },
              ].map((step) => (
                <div
                  key={step.label}
                  className="rounded-lg bg-[#080D12] border border-[#223042] px-3 py-2.5 text-center"
                >
                  <div className={`text-lg sm:text-xl font-bold font-mono ${step.cls}`}>
                    {step.val}
                  </div>
                  <div className="text-[11px] font-mono text-slate-400">
                    {step.label}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Signature Element: Selected Task Fail -> Pass Proof Bar */}
          {selectedTask && (
            <div className="rounded-lg bg-[#080D12] border border-[#223042] p-3.5 grid md:grid-cols-3 gap-3 items-center">
              <div className="flex items-center gap-3">
                <span className="px-2 py-1 rounded bg-rose-500/15 border border-rose-500/35 font-mono text-xs text-rose-300">
                  nop = 0.0
                </span>
                <div className="text-xs">
                  <div className="font-medium text-slate-200">
                    Unpatched Container
                  </div>
                  <div className="text-slate-400 font-mono">
                    {selectedNop?.detail || "Feature tests fail, 2,434 P2P pass"}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-3 md:border-x md:border-[#223042] md:px-4">
                <span className="px-2 py-1 rounded bg-emerald-500/15 border border-emerald-500/35 font-mono text-xs text-emerald-300">
                  oracle = 1.0
                </span>
                <div className="text-xs">
                  <div className="font-medium text-slate-200">
                    With solve.sh Patch
                  </div>
                  <div className="text-slate-400 font-mono">
                    {selectedOracle?.detail || "All feature + regression pass"}
                  </div>
                </div>
              </div>

              <div className="flex flex-col gap-1 md:pl-2">
                <div className="text-[11px] font-mono text-slate-400 uppercase">
                  G3 7-Op AST Mutation Kill Meter
                </div>
                <MutationMeter gate={selectedG3} />
              </div>
            </div>
          )}
        </section>

        {/* Scorecard Table */}
        <section className="rounded-xl border border-[#223042] bg-[#111923] overflow-hidden">
          <div className="px-4 py-3 border-b border-[#223042] flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-white">
                Stage-6 Validated Tasks (5 / 5 Change Buckets)
              </h2>
              <p className="text-xs text-slate-400">
                Select any task to inspect its agent-visible spec, reference diff, tests, mutants, or run live checks.
              </p>
            </div>
            <div className="flex items-center gap-2 text-[11px] font-mono">
              <span className="text-emerald-300">■ Hard Gate Pass</span>
              <span className="text-amber-300">■ Diagnostic Signal</span>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-[#080D12] text-[11px] font-mono text-slate-400 uppercase border-b border-[#223042]">
                <tr>
                  <th className="px-4 py-2.5">Task Slug</th>
                  <th className="px-4 py-2.5">Bucket</th>
                  <th className="px-4 py-2.5">G1 nop</th>
                  <th className="px-4 py-2.5">G2 oracle</th>
                  <th className="px-4 py-2.5">G3 AST Mut (Scored)</th>
                  <th className="px-4 py-2.5">G4 Judge</th>
                  <th className="px-4 py-2.5">G5 / G6 / G7</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#223042]/70">
                {run?.tasks.map((t) => {
                  const selected = t.slug === selectedSlug;
                  return (
                    <tr
                      key={t.slug}
                      onClick={() => setSelectedSlug(t.slug)}
                      className={`cursor-pointer transition-colors ${
                        selected ? "bg-sky-500/10" : "hover:bg-slate-800/35"
                      }`}
                    >
                      <td className="px-4 py-3 font-mono text-xs font-medium text-sky-300">
                        {selected ? "▶ " : ""}
                        {t.slug}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-300">
                        {t.bucket}
                      </td>
                      <td className="px-4 py-3">
                        <GateBadge passed={t.gates["G1_nop"]?.passed} label="0.0" />
                      </td>
                      <td className="px-4 py-3">
                        <GateBadge passed={t.gates["G2_oracle"]?.passed} label="1.0" />
                      </td>
                      <td className="px-4 py-3">
                        <MutationMeter gate={t.gates["G3_mutation"]} />
                      </td>
                      <td className="px-4 py-3">
                        <GateBadge
                          passed={t.gates["G4_spec_alignment"]?.passed}
                          label={
                            t.gates["G4_spec_alignment"]?.passed ? "PASS" : "WARN"
                          }
                          diagnostic
                        />
                      </td>
                      <td className="px-4 py-3 space-x-1 whitespace-nowrap">
                        <GateBadge passed={t.gates["G5_flakiness"]?.passed} label="3×" />
                        <GateBadge passed={t.gates["G6_hygiene"]?.passed} label="G6" />
                        <GateBadge passed={t.gates["G7_behavioral"]?.passed} label="G7" />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        {/* Task Inspector */}
        {detail && (
          <section className="rounded-xl border border-[#223042] bg-[#111923] overflow-hidden">
            <div className="px-4 py-3 border-b border-[#223042] flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-white font-mono">
                  {detail.slug}
                </h2>
                <p className="text-xs text-slate-400">
                  Bucket <span className="text-sky-300 font-mono">{detail.bucket}</span> ·{" "}
                  {detail.fail_to_pass.length} feature tests ·{" "}
                  {detail.pass_to_pass_count} regression tests
                </p>
              </div>

              <div className="flex flex-wrap gap-1.5" role="tablist">
                {(
                  [
                    ["spec", "Spec (instruction.md)"],
                    ["diff", "Reference Patch"],
                    ["gates", "Gates & Mutants"],
                    ["runner", "Live Runner"],
                    ["propose", "Propose Sandbox"],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    role="tab"
                    aria-selected={tab === key}
                    onClick={() => setTab(key)}
                    className={`px-3 py-1.5 rounded-md text-xs font-mono transition-colors focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                      tab === key
                        ? "bg-sky-400 text-slate-950 font-semibold"
                        : "bg-[#080D12] text-slate-300 border border-[#223042] hover:border-sky-400/50"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <div className="p-4">
              {tab === "spec" && (
                <div className="grid lg:grid-cols-3 gap-4">
                  <div className="lg:col-span-2 space-y-2">
                    <div className="text-xs font-mono text-slate-400">
                      instruction.md (the only file visible to evaluated agents)
                    </div>
                    <pre className="p-4 rounded-lg bg-[#080D12] border border-[#223042] text-xs text-slate-200 overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-[480px]">
                      {detail.instruction_md}
                    </pre>
                  </div>
                  <div className="space-y-3">
                    <div className="text-xs font-mono text-slate-400">
                      task.toml & Dockerfile
                    </div>
                    <pre className="p-4 rounded-lg bg-[#080D12] border border-[#223042] text-xs text-slate-300 overflow-x-auto whitespace-pre-wrap max-h-[240px]">
                      {detail.task_toml}
                    </pre>
                    <pre className="p-4 rounded-lg bg-[#080D12] border border-[#223042] text-xs text-slate-400 overflow-x-auto whitespace-pre-wrap max-h-[220px]">
                      {detail.dockerfile}
                    </pre>
                  </div>
                </div>
              )}

              {tab === "diff" && (
                <div className="space-y-2">
                  <div className="text-xs font-mono text-slate-400">
                    solution/solve.sh (oracle patch applied via git apply)
                  </div>
                  <pre className="p-4 rounded-lg bg-[#080D12] border border-[#223042] text-xs overflow-x-auto max-h-[500px] leading-relaxed">
                    {detail.solve_sh.split("\n").map((line, i) => {
                      const cls =
                        line.startsWith("+") && !line.startsWith("+++")
                          ? "text-emerald-300"
                          : line.startsWith("-") && !line.startsWith("---")
                          ? "text-rose-300"
                          : line.startsWith("@@")
                          ? "text-sky-300"
                          : "text-slate-300";
                      return (
                        <div key={i} className={cls}>
                          {line}
                        </div>
                      );
                    })}
                  </pre>
                </div>
              )}

              {tab === "gates" && (
                <div className="grid lg:grid-cols-2 gap-4">
                  <div className="space-y-3">
                    <div className="text-xs font-mono text-slate-400">
                      Gate Evidence (G1–G8c)
                    </div>
                    <div className="space-y-2 max-h-[360px] overflow-y-auto pr-1">
                      {detail.evidence.gates?.map((g) => (
                        <div
                          key={g.gate}
                          className="p-3 rounded-lg bg-[#080D12] border border-[#223042] text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-mono font-semibold text-sky-300">
                              {g.gate}
                            </span>
                            <GateBadge
                              passed={g.passed}
                              label={g.passed ? "PASS" : "WARN"}
                              diagnostic={[
                                "G3_mutation",
                                "G4_spec_alignment",
                                "G8b_solvability",
                                "G8c_alt_solution",
                              ].includes(g.gate)}
                            />
                          </div>
                          <p className="text-slate-300 leading-relaxed">
                            {g.detail}
                          </p>
                        </div>
                      ))}
                    </div>

                    {survivingMutants.length > 0 && (
                      <div className="p-3 rounded-lg bg-[#080D12] border border-amber-500/25 space-y-1.5">
                        <div className="text-xs font-mono text-amber-300">
                          Surviving Mutants ({survivingMutants.length})
                        </div>
                        <div className="space-y-1 text-[11px] font-mono text-slate-400 max-h-28 overflow-y-auto">
                          {survivingMutants.map((m, idx) => (
                            <div key={idx}>
                              {String(m.file)}:{String(m.line)} ({String(m.operator)})
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="space-y-2">
                    <div className="text-xs font-mono text-slate-400">
                      tests/test_feature.py ({detail.fail_to_pass.length} fail_to_pass tests)
                    </div>
                    <pre className="p-4 rounded-lg bg-[#080D12] border border-[#223042] text-xs text-slate-200 overflow-x-auto max-h-[500px]">
                      {detail.test_feature_py}
                    </pre>
                  </div>
                </div>
              )}

              {tab === "runner" && (
                <div className="space-y-4">
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={handleRunHygiene}
                      className="px-3.5 py-2 rounded-md bg-sky-400 hover:bg-sky-300 text-slate-950 font-mono text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-sky-300"
                    >
                      Run G6 hygiene check
                    </button>
                    <button
                      onClick={() => handleStartHarbor("nop")}
                      className="px-3.5 py-2 rounded-md bg-[#080D12] hover:bg-slate-800 border border-[#223042] text-slate-100 font-mono text-xs focus:outline-none focus:ring-2 focus:ring-sky-400"
                    >
                      Run Harbor nop
                    </button>
                    <button
                      onClick={() => handleStartHarbor("oracle")}
                      className="px-3.5 py-2 rounded-md bg-emerald-600 hover:bg-emerald-500 text-white font-mono text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-emerald-400"
                    >
                      Run Harbor oracle
                    </button>
                    <a
                      href={getTaskDownloadUrl(detail.slug)}
                      className="px-3.5 py-2 rounded-md bg-[#080D12] hover:bg-slate-800 border border-[#223042] text-sky-300 font-mono text-xs"
                    >
                      Download Harbor package (.zip)
                    </a>
                  </div>

                  {hygieneResult && (
                    <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/35 text-xs font-mono text-emerald-200">
                      G6_hygiene: {hygieneResult.passed ? "PASS" : "FAIL"} —{" "}
                      {hygieneResult.detail}
                    </div>
                  )}
                  {hygieneError && (
                    <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/35 text-xs font-mono text-amber-200">
                      {hygieneError} — Start FastAPI locally or set NEXT_PUBLIC_API_URL.
                    </div>
                  )}

                  {harborError && (
                    <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/35 text-xs font-mono text-amber-200">
                      {harborError} — Use the Harbor CLI commands below on a Docker host.
                    </div>
                  )}

                  {harborJob && (
                    <div className="p-3 rounded-lg bg-[#080D12] border border-[#223042] space-y-2">
                      <div className="flex items-center justify-between text-xs font-mono">
                        <span>
                          Job {harborJob.job_id} ({harborJob.agent}) —{" "}
                          <span className="text-sky-300">{harborJob.status}</span>
                        </span>
                        {harborJob.reward !== null && (
                          <span className="text-emerald-300 font-semibold">
                            reward={harborJob.reward}
                          </span>
                        )}
                      </div>
                      <pre className="text-xs text-slate-300 overflow-x-auto max-h-64 whitespace-pre-wrap">
                        {harborJob.logs || "Waiting for Harbor container output..."}
                      </pre>
                    </div>
                  )}

                  <div className="p-4 rounded-lg bg-[#080D12] border border-[#223042] space-y-2.5">
                    <div className="text-xs font-mono text-slate-400">
                      Independent Harbor 0.25.x verification commands:
                    </div>
                    {(["nop", "oracle"] as const).map((agent) => {
                      const cmd = `harbor run -p runs/submission_5/tasks/${detail.slug} -a ${agent} -k 1 -o runs/val_${agent} --no-delete -y`;
                      return (
                        <div
                          key={agent}
                          className="flex items-center justify-between gap-2 bg-[#111923] px-3 py-2 rounded border border-[#223042]"
                        >
                          <code className="text-xs text-slate-200 overflow-x-auto">
                            {cmd}
                          </code>
                          <button
                            onClick={() => copyCommand(cmd)}
                            className="shrink-0 px-2.5 py-1 rounded bg-[#080D12] hover:bg-slate-800 border border-[#223042] text-xs font-mono text-sky-300"
                          >
                            {copiedCmd === cmd ? "Copied" : "Copy"}
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {tab === "propose" && (
                <div className="grid lg:grid-cols-2 gap-4">
                  <form onSubmit={handlePropose} className="space-y-3">
                    <div>
                      <label className="block text-xs font-mono text-slate-400 mb-1">
                        New Feature Idea (pallets/click)
                      </label>
                      <input
                        value={idea}
                        onChange={(e) => setIdea(e.target.value)}
                        className="w-full px-3 py-2 rounded-md bg-[#080D12] border border-[#223042] text-sm text-white focus:outline-none focus:border-sky-400"
                        required
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-mono text-slate-400 mb-1">
                          Change Bucket (G8)
                        </label>
                        <select
                          value={bucket}
                          onChange={(e) => setBucket(e.target.value)}
                          className="w-full px-3 py-2 rounded-md bg-[#080D12] border border-[#223042] text-sm text-white focus:outline-none focus:border-sky-400"
                        >
                          <option value="new_rule">new_rule</option>
                          <option value="config_defaults">config_defaults</option>
                          <option value="feature_interaction">feature_interaction</option>
                          <option value="validation_semantics">validation_semantics</option>
                          <option value="output_formatting">output_formatting</option>
                        </select>
                      </div>
                      <div>
                        <label className="block text-xs font-mono text-slate-400 mb-1">
                          Target Module
                        </label>
                        <input
                          value={targetModule}
                          onChange={(e) => setTargetModule(e.target.value)}
                          className="w-full px-3 py-2 rounded-md bg-[#080D12] border border-[#223042] text-sm text-white font-mono focus:outline-none focus:border-sky-400"
                        />
                      </div>
                    </div>
                    <button
                      type="submit"
                      disabled={proposeBusy}
                      className="px-4 py-2 rounded-md bg-sky-400 hover:bg-sky-300 text-slate-950 font-mono text-xs font-semibold disabled:opacity-50"
                    >
                      {proposeBusy ? "Checking gates..." : "Run pre-gate check"}
                    </button>
                  </form>

                  <div className="p-4 rounded-lg bg-[#080D12] border border-[#223042] space-y-3">
                    {!proposeOut ? (
                      <p className="text-xs text-slate-400 leading-relaxed">
                        Enter a Click feature idea to run G7 lexical novelty, G8 bucket assignment, and G6 offline hygiene pre-checks.
                      </p>
                    ) : (
                      <>
                        <div className="flex items-center justify-between text-xs font-mono">
                          <span className="text-sky-300">{proposeOut.task_slug}</span>
                          <span className="text-slate-400">{proposeOut.mode}</span>
                        </div>
                        <div className="space-y-1.5">
                          {Object.entries(proposeOut.gates).map(([k, v]) => (
                            <div key={k} className="text-xs flex items-center gap-2">
                              <GateBadge passed={v.passed} label={k} />
                              <span className="text-slate-300">{v.detail}</span>
                            </div>
                          ))}
                        </div>
                        <ul className="text-xs text-slate-300 space-y-1 pt-2 border-t border-[#223042]">
                          {proposeOut.requirements.map((r, idx) => (
                            <li key={idx}>{r}</li>
                          ))}
                        </ul>
                      </>
                    )}
                  </div>
                </div>
              )}
            </div>
          </section>
        )}

        {/* Rejected Candidates */}
        {run && run.rejected.length > 0 && (
          <section className="rounded-xl border border-[#223042] bg-[#111923] p-4 space-y-3">
            <h2 className="text-sm font-semibold text-white">
              Fail-Closed Guard Rejections ({run.rejected.length})
            </h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {run.rejected.map((r) => (
                <div
                  key={r.task_slug}
                  className="p-3 rounded-lg bg-[#080D12] border border-rose-500/25 text-xs space-y-1"
                >
                  <div className="font-mono text-rose-300 font-semibold">
                    {r.task_slug}
                  </div>
                  <div className="font-mono text-slate-400">
                    {r.gate} · {r.bucket}
                  </div>
                  <div className="text-slate-300">{r.reason}</div>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
