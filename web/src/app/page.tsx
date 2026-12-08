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

function GatePill({
  passed,
  label,
  scored = false,
}: {
  passed?: boolean;
  label: string;
  scored?: boolean;
}) {
  if (passed === undefined) {
    return (
      <span className="inline-flex items-center rounded px-2 py-0.5 text-xs font-mono bg-slate-800 text-slate-400">
        {label}
      </span>
    );
  }
  const color = passed
    ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
    : scored
    ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
    : "bg-rose-500/15 text-rose-300 border border-rose-500/30";
  return (
    <span className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-mono ${color}`}>
      {passed ? "✓" : "✗"} {label}
    </span>
  );
}

function mutationText(gate?: GateResult): { pct: string; passed: boolean } {
  if (!gate) return { pct: "n/a", passed: false };
  const m = gate.metrics as Record<string, unknown> | undefined;
  if (m && typeof m.killed === "number" && typeof m.total === "number" && m.total > 0) {
    const pct = Math.round((m.killed / m.total) * 100);
    return { pct: `${pct}% (${m.killed}/${m.total})`, passed: gate.passed };
  }
  return { pct: gate.detail || "n/a", passed: gate.passed };
}

export default function Home() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [run, setRun] = useState<RunOverview | null>(null);
  const [selectedSlug, setSelectedSlug] = useState<string>("");
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const [tab, setTab] = useState<InspectorTab>("spec");

  // Live runner states
  const [hygieneResult, setHygieneResult] = useState<GateResult | null>(null);
  const [hygieneError, setHygieneError] = useState<string>("");
  const [harborJob, setHarborJob] = useState<HarborJob | null>(null);
  const [harborError, setHarborError] = useState<string>("");
  const [copiedCmd, setCopiedCmd] = useState<string>("");

  // Propose sandbox states
  const [idea, setIdea] = useState("Add strict envvar prefix validation for Click options");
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
      setHygieneError(err instanceof Error ? err.message : "Hygiene check failed");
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
      setHarborError(err instanceof Error ? err.message : "Failed to start Harbor job");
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

  return (
    <div className="min-h-screen bg-[#0A0D10] text-slate-100">
      {/* Header */}
      <header className="border-b border-slate-800/80 bg-[#0F141B]/90 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="px-2.5 py-1 rounded bg-cyan-500/15 border border-cyan-500/30 text-cyan-300 font-mono text-xs font-semibold">
              fail2pass
            </span>
            <div>
              <h1 className="text-base sm:text-lg font-semibold tracking-tight text-white">
                Innodata Coding Task Factory <span className="text-slate-400 font-normal">· Track 1</span>
              </h1>
              <p className="text-xs font-mono text-slate-400">
                pallets/click@8.5.1 ({run?.base_commit.slice(0, 8) || "cf19179e"}) · Harbor 0.25.x
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
            <span
              className={`px-2.5 py-1 rounded border ${
                health?.live_backend
                  ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                  : "bg-amber-500/10 border-amber-500/30 text-amber-300"
              }`}
              title={`API Base: ${API_BASE}`}
            >
              {health?.live_backend ? "● Live FastAPI Connected" : "● Snapshot Mode (API Offline)"}
            </span>
            <span
              className={`px-2.5 py-1 rounded border ${
                health?.docker_available && health?.harbor_available
                  ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                  : "bg-slate-800 border-slate-700 text-slate-300"
              }`}
            >
              {health?.docker_available && health?.harbor_available
                ? "Docker + Harbor Ready"
                : "Docker Local / CLI"}
            </span>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        {/* KPI Strip */}
        <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-lg border border-slate-800 bg-[#11161D] p-4">
            <p className="text-xs font-mono text-slate-400 uppercase">Hard Blocking Gates</p>
            <p className="mt-1 text-2xl font-bold text-emerald-400">5 / 5 PASS</p>
            <p className="mt-1 text-xs text-slate-400">
              G1 nop 0.0 · G2 oracle 1.0 · G5 3× · G6 · G7
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-[#11161D] p-4">
            <p className="text-xs font-mono text-slate-400 uppercase">Pipeline Funnel</p>
            <p className="mt-1 text-2xl font-bold text-cyan-300">
              {run?.funnel.proposed ?? 20} → {run?.funnel.stage6_tasks ?? 5}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {run?.funnel.rejected_guards ?? 4} guard-rejected · 5 distinct buckets
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-[#11161D] p-4">
            <p className="text-xs font-mono text-slate-400 uppercase">Scored G3 AST Mutation</p>
            <p className="mt-1 text-2xl font-bold text-white">63% avg</p>
            <p className="mt-1 text-xs text-slate-400">
              33%–80% range (2/5 ≥ 70% threshold)
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-[#11161D] p-4">
            <p className="text-xs font-mono text-slate-400 uppercase">Manual Task Edits</p>
            <p className="mt-1 text-2xl font-bold text-emerald-400">0 edits</p>
            <p className="mt-1 text-xs text-slate-400">
              G4 LLM judge 5/5 evaluated (2/5 strict)
            </p>
          </div>
        </section>

        {/* Scorecard Table */}
        <section className="rounded-lg border border-slate-800 bg-[#11161D] overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-800 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-white">
                Stage-6 Harbor Task Packages ({run?.tasks.length ?? 0} / 5 Buckets)
              </h2>
              <p className="text-xs text-slate-400">
                Click any row to inspect instruction.md, reference patch, feature tests, or run live validation.
              </p>
            </div>
            <span className="text-xs font-mono text-slate-400">
              Run: runs/{run?.run_name || "submission_5"}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-[#0C1015] text-xs font-mono text-slate-400 uppercase border-b border-slate-800">
                <tr>
                  <th className="px-4 py-2.5">Task Slug</th>
                  <th className="px-4 py-2.5">Bucket</th>
                  <th className="px-4 py-2.5">G1 nop</th>
                  <th className="px-4 py-2.5">G2 oracle</th>
                  <th className="px-4 py-2.5">G3 AST Mut</th>
                  <th className="px-4 py-2.5">G4 Judge</th>
                  <th className="px-4 py-2.5">G5 3×</th>
                  <th className="px-4 py-2.5">G6 / G7</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {run?.tasks.map((t) => {
                  const mut = mutationText(t.gates["G3_mutation"]);
                  const selected = t.slug === selectedSlug;
                  return (
                    <tr
                      key={t.slug}
                      onClick={() => setSelectedSlug(t.slug)}
                      className={`cursor-pointer transition-colors ${
                        selected
                          ? "bg-cyan-500/10"
                          : "hover:bg-slate-800/40"
                      }`}
                    >
                      <td className="px-4 py-3 font-mono text-xs text-cyan-300 font-medium">
                        {selected ? "▶ " : ""}
                        {t.slug}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-300">
                        {t.bucket}
                      </td>
                      <td className="px-4 py-3">
                        <GatePill passed={t.gates["G1_nop"]?.passed} label="0.0" />
                      </td>
                      <td className="px-4 py-3">
                        <GatePill passed={t.gates["G2_oracle"]?.passed} label="1.0" />
                      </td>
                      <td className="px-4 py-3">
                        <GatePill passed={mut.passed} label={mut.pct} scored />
                      </td>
                      <td className="px-4 py-3">
                        <GatePill
                          passed={t.gates["G4_spec_alignment"]?.passed}
                          label={t.gates["G4_spec_alignment"]?.passed ? "PASS" : "WARN"}
                          scored
                        />
                      </td>
                      <td className="px-4 py-3">
                        <GatePill passed={t.gates["G5_flakiness"]?.passed} label="3×" />
                      </td>
                      <td className="px-4 py-3 space-x-1">
                        <GatePill passed={t.gates["G6_hygiene"]?.passed} label="G6" />
                        <GatePill passed={t.gates["G7_behavioral"]?.passed} label="G7" />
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
          <section className="rounded-lg border border-slate-800 bg-[#11161D] overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-white font-mono">
                  Inspector — {detail.slug}
                </h2>
                <p className="text-xs text-slate-400">
                  Bucket: <span className="text-cyan-300 font-mono">{detail.bucket}</span> ·{" "}
                  {detail.fail_to_pass.length} fail_to_pass tests · {detail.pass_to_pass_count}{" "}
                  pass_to_pass tests
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(
                  [
                    ["spec", "1. Spec (instruction.md)"],
                    ["diff", "2. Reference Patch"],
                    ["gates", "3. Gates & Tests"],
                    ["runner", "4. Live Runner (Docker / G6)"],
                    ["propose", "5. Propose Sandbox"],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    onClick={() => setTab(key)}
                    className={`px-3 py-1.5 rounded text-xs font-mono transition-colors ${
                      tab === key
                        ? "bg-cyan-500 text-slate-950 font-semibold"
                        : "bg-slate-800 text-slate-300 hover:bg-slate-700"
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
                      instruction.md (ONLY file visible to evaluated agent)
                    </div>
                    <pre className="p-4 rounded bg-[#0A0D10] border border-slate-800 text-xs text-slate-200 overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-[460px]">
                      {detail.instruction_md}
                    </pre>
                  </div>
                  <div className="space-y-2">
                    <div className="text-xs font-mono text-slate-400">task.toml</div>
                    <pre className="p-4 rounded bg-[#0A0D10] border border-slate-800 text-xs text-slate-300 overflow-x-auto whitespace-pre-wrap max-h-[460px]">
                      {detail.task_toml}
                    </pre>
                  </div>
                </div>
              )}

              {tab === "diff" && (
                <div className="space-y-2">
                  <div className="text-xs font-mono text-slate-400">
                    solution/solve.sh (reference patch applied via git apply)
                  </div>
                  <pre className="p-4 rounded bg-[#0A0D10] border border-slate-800 text-xs overflow-x-auto max-h-[480px] leading-relaxed">
                    {detail.solve_sh.split("\n").map((line, i) => {
                      const cls = line.startsWith("+") && !line.startsWith("+++")
                        ? "text-emerald-300"
                        : line.startsWith("-") && !line.startsWith("---")
                        ? "text-rose-300"
                        : line.startsWith("@@")
                        ? "text-cyan-300"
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
                  <div className="space-y-2">
                    <div className="text-xs font-mono text-slate-400">
                      Gate Evidence (G1–G8c)
                    </div>
                    <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
                      {detail.evidence.gates?.map((g) => (
                        <div
                          key={g.gate}
                          className="p-3 rounded bg-[#0A0D10] border border-slate-800 text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-mono font-semibold text-cyan-300">
                              {g.gate}
                            </span>
                            <GatePill
                              passed={g.passed}
                              label={g.passed ? "PASS" : "FAIL / WARN"}
                              scored={["G3_mutation", "G4_spec_alignment", "G8b_solvability", "G8c_alt_solution"].includes(g.gate)}
                            />
                          </div>
                          <p className="text-slate-300 leading-relaxed">{g.detail}</p>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="space-y-2">
                    <div className="text-xs font-mono text-slate-400">
                      tests/test_feature.py ({detail.fail_to_pass.length} fail_to_pass tests)
                    </div>
                    <pre className="p-4 rounded bg-[#0A0D10] border border-slate-800 text-xs text-slate-200 overflow-x-auto max-h-[460px]">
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
                      className="px-3 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-mono text-xs font-semibold"
                    >
                      Run Live G6 Hygiene Check
                    </button>
                    <button
                      onClick={() => handleStartHarbor("nop")}
                      className="px-3 py-2 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-100 font-mono text-xs"
                    >
                      Run Harbor nop (Docker)
                    </button>
                    <button
                      onClick={() => handleStartHarbor("oracle")}
                      className="px-3 py-2 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-mono text-xs font-semibold"
                    >
                      Run Harbor oracle (Docker)
                    </button>
                    <a
                      href={getTaskDownloadUrl(detail.slug)}
                      className="px-3 py-2 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-cyan-300 font-mono text-xs"
                    >
                      Download Harbor .zip
                    </a>
                  </div>

                  {hygieneResult && (
                    <div className="p-3 rounded bg-emerald-500/10 border border-emerald-500/30 text-xs font-mono text-emerald-200">
                      Live G6_hygiene: {hygieneResult.passed ? "PASS" : "FAIL"} —{" "}
                      {hygieneResult.detail}
                    </div>
                  )}
                  {hygieneError && (
                    <div className="p-3 rounded bg-amber-500/10 border border-amber-500/30 text-xs font-mono text-amber-200">
                      {hygieneError}
                    </div>
                  )}

                  {harborError && (
                    <div className="p-3 rounded bg-amber-500/10 border border-amber-500/30 text-xs font-mono text-amber-200 space-y-1">
                      <div>{harborError}</div>
                      <div className="text-slate-300">
                        Run locally or on Docker host:
                      </div>
                    </div>
                  )}

                  {harborJob && (
                    <div className="p-3 rounded bg-[#0A0D10] border border-slate-800 space-y-2">
                      <div className="flex items-center justify-between text-xs font-mono">
                        <span>
                          Job {harborJob.job_id} ({harborJob.agent}) —{" "}
                          <span className="text-cyan-300">{harborJob.status}</span>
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

                  <div className="p-3 rounded bg-[#0A0D10] border border-slate-800 space-y-2">
                    <div className="text-xs font-mono text-slate-400">
                      Verify locally with Harbor 0.25.x:
                    </div>
                    {(["nop", "oracle"] as const).map((agent) => {
                      const cmd = `harbor run -p runs/submission_5/tasks/${detail.slug} -a ${agent} -k 1 -o runs/val_${agent} --no-delete -y`;
                      return (
                        <div
                          key={agent}
                          className="flex items-center justify-between gap-2 bg-[#11161D] px-3 py-2 rounded border border-slate-800"
                        >
                          <code className="text-xs text-slate-200 overflow-x-auto">
                            {cmd}
                          </code>
                          <button
                            onClick={() => copyCommand(cmd)}
                            className="shrink-0 px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-xs font-mono text-cyan-300"
                          >
                            {copiedCmd === cmd ? "Copied!" : "Copy"}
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
                        Feature Idea (pallets/click)
                      </label>
                      <input
                        value={idea}
                        onChange={(e) => setIdea(e.target.value)}
                        className="w-full px-3 py-2 rounded bg-[#0A0D10] border border-slate-700 text-sm text-white"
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
                          className="w-full px-3 py-2 rounded bg-[#0A0D10] border border-slate-700 text-sm text-white"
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
                          className="w-full px-3 py-2 rounded bg-[#0A0D10] border border-slate-700 text-sm text-white font-mono"
                        />
                      </div>
                    </div>
                    <button
                      type="submit"
                      disabled={proposeBusy}
                      className="px-4 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-mono text-xs font-semibold disabled:opacity-50"
                    >
                      {proposeBusy ? "Checking Gates..." : "Run Spec & Pre-Gate Check"}
                    </button>
                  </form>

                  <div className="p-4 rounded bg-[#0A0D10] border border-slate-800 space-y-3">
                    {!proposeOut ? (
                      <p className="text-xs text-slate-400">
                        Submit a feature idea to run G7 lexical novelty, G8 bucket assignment, and G6 offline hygiene pre-checks.
                      </p>
                    ) : (
                      <>
                        <div className="flex items-center justify-between text-xs font-mono">
                          <span className="text-cyan-300">{proposeOut.task_slug}</span>
                          <span className="text-slate-400">{proposeOut.mode}</span>
                        </div>
                        <div className="space-y-1.5">
                          {Object.entries(proposeOut.gates).map(([k, v]) => (
                            <div key={k} className="text-xs flex items-center gap-2">
                              <GatePill passed={v.passed} label={k} />
                              <span className="text-slate-300">{v.detail}</span>
                            </div>
                          ))}
                        </div>
                        <ul className="text-xs text-slate-300 space-y-1 pt-2 border-t border-slate-800">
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
          <section className="rounded-lg border border-slate-800 bg-[#11161D] p-4 space-y-2">
            <h2 className="text-sm font-semibold text-white">
              Fail-Closed Guard Rejections ({run.rejected.length})
            </h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {run.rejected.map((r) => (
                <div
                  key={r.task_slug}
                  className="p-3 rounded bg-[#0A0D10] border border-rose-500/20 text-xs space-y-1"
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
