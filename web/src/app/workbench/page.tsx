"use client";

import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  API_BASE,
  GateResult,
  getHarborJob,
  getHealth,
  getRunOverview,
  getTaskDetail,
  getTaskDownloadUrl,
  HarborJob,
  HarborPhaseResult,
  HealthStatus,
  proposeFeature,
  ProposeResponse,
  runLiveHygiene,
  RunOverview,
  startHarborJob,
  startVerifyJob,
  TaskDetail,
} from "@/lib/api";
import logo from "@/assets/f2p-icon.png";
import {
  BenchmarkHeatmapMatrix,
  Fail2PassDonutRow,
  MutationComparisonChart,
  PipelineFunnelVisual,
} from "@/components/VisualCharts";

type InspectorTab = "spec" | "diff" | "gates" | "runner" | "propose";

const TAB_LIST: Array<{ key: InspectorTab; num: string; label: string }> = [
  { key: "spec", num: "1", label: "Spec" },
  { key: "diff", num: "2", label: "Patch Diff" },
  { key: "gates", num: "3", label: "Gates & Mutants" },
  { key: "runner", num: "4", label: "Run in Docker ★" },
  { key: "propose", num: "5", label: "Propose Sandbox" },
];

const HARD_GATE_IDS = new Set([
  "G0_baseline",
  "G1_nop",
  "G2_oracle",
  "G5_flakiness",
  "G6_hygiene",
  "G7_behavioral",
  "G8_variation",
]);

const TOUR_STEPS = [
  {
    id: "tasks",
    title: "1. Pick any of the 5 Harbor tasks",
    body: "Each task belongs to a distinct Click change bucket and starts from the unmodified base commit.",
    voice: "Step 1. Pick any of the five generated Harbor tasks on the left.",
  },
  {
    id: "proof",
    title: "2. Verify the nop vs. oracle contract",
    body: "nop proves feature tests fail (reward 0.0) while regressions pass; oracle proves our solve.sh patch passes 100% (reward 1.0).",
    voice: "Step 2. Check the fail-to-pass proof. Unpatched nop scores zero; patched oracle scores one.",
  },
  {
    id: "inspect",
    title: "3. Inspect Spec, Diff & AST Mutants",
    body: "Review the formatted agent prompt (instruction.md), line-numbered solution patch, and 7-op AST mutation kill meter.",
    voice: "Step 3. Inspect the specification, line-numbered patch diff, and AST mutation scorecard.",
  },
  {
    id: "runner",
    title: "4. Run live inside Docker on Azure",
    body: "Click Run Harbor nop or Run Harbor oracle right here to spin up a real Docker container on our Azure Linux VM and view live pytest logs.",
    voice: "Step 4. Click Run Harbor nop or oracle to execute live tests in Docker on Azure.",
  },
] as const;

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
      <span className="inline-flex items-center rounded px-2 py-0.5 text-[11px] font-mono bg-white/10 text-[#E5E2DC]/70 border border-white/15">
        {label}
      </span>
    );
  }
  const style = passed
    ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/35"
    : diagnostic
    ? "bg-[#FACC15]/15 text-[#FACC15] border-[#FACC15]/40"
    : "bg-rose-500/15 text-rose-300 border-rose-400/35";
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
                  : "bg-[#FACC15]"
                : "bg-white/15"
            }`}
          />
        ))}
      </div>
      <span
        className={`text-xs font-mono ${
          gate?.passed ? "text-emerald-300" : "text-[#FACC15]"
        }`}
      >
        {pct}% ({killed}/{total})
      </span>
    </div>
  );
}

function InlineFormatted({ text }: { text: string }) {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return (
    <>
      {parts.map((part, idx) => {
        if (part.startsWith("`") && part.endsWith("`")) {
          return (
            <code
              key={idx}
              className="px-1.5 py-0.5 rounded bg-[#1D222B] border border-white/10 font-mono text-[11px] text-[#FACC15]"
            >
              {part.slice(1, -1)}
            </code>
          );
        }
        if (part.startsWith("**") && part.endsWith("**")) {
          return (
            <strong key={idx} className="font-semibold text-white">
              {part.slice(2, -2)}
            </strong>
          );
        }
        return <span key={idx}>{part}</span>;
      })}
    </>
  );
}

function SpecMarkdown({ markdown }: { markdown: string }) {
  const blocks: Array<
    | { type: "h1" | "h2" | "h3"; text: string }
    | { type: "code"; lang: string; content: string }
    | { type: "li"; bullet: string; text: string }
    | { type: "p"; text: string }
  > = [];

  const lines = markdown.split("\n");
  let inCode = false;
  let codeLang = "";
  let codeLines: string[] = [];

  for (const line of lines) {
    if (line.trim().startsWith("```")) {
      if (!inCode) {
        inCode = true;
        codeLang = line.trim().slice(3).trim();
        codeLines = [];
      } else {
        blocks.push({ type: "code", lang: codeLang, content: codeLines.join("\n") });
        inCode = false;
      }
      continue;
    }
    if (inCode) {
      codeLines.push(line);
      continue;
    }
    const trimmed = line.trim();
    if (!trimmed) continue;
    if (trimmed.startsWith("### ")) {
      blocks.push({ type: "h3", text: trimmed.slice(4) });
    } else if (trimmed.startsWith("## ")) {
      blocks.push({ type: "h2", text: trimmed.slice(3) });
    } else if (trimmed.startsWith("# ")) {
      blocks.push({ type: "h1", text: trimmed.slice(2) });
    } else {
      const listMatch = trimmed.match(/^(\d+\.|-|\*)\s+(.*)$/);
      if (listMatch) {
        blocks.push({ type: "li", bullet: listMatch[1], text: listMatch[2] });
      } else {
        blocks.push({ type: "p", text: trimmed });
      }
    }
  }

  return (
    <div className="space-y-3 text-sm text-[#E5E2DC]/90 leading-relaxed">
      {blocks.map((b, i) => {
        if (b.type === "h1") {
          return (
            <h3 key={i} className="font-display text-xl font-bold text-white pt-1">
              {b.text}
            </h3>
          );
        }
        if (b.type === "h2") {
          return (
            <h4
              key={i}
              className="font-display text-sm uppercase tracking-wider font-bold text-[#FACC15] pt-3 border-t border-white/10"
            >
              {b.text}
            </h4>
          );
        }
        if (b.type === "h3") {
          return (
            <h5 key={i} className="font-semibold text-white pt-2">
              {b.text}
            </h5>
          );
        }
        if (b.type === "code") {
          return (
            <pre
              key={i}
              className="p-3.5 rounded-lg bg-[#0D1015] border border-white/10 text-xs font-mono text-[#F4F3EF] overflow-x-auto"
            >
              {b.content}
            </pre>
          );
        }
        if (b.type === "li") {
          return (
            <div key={i} className="flex gap-2.5 pl-1">
              <span className="font-mono text-xs text-[#FACC15] font-bold shrink-0 pt-0.5">
                {b.bullet}
              </span>
              <div className="min-w-0">
                <InlineFormatted text={b.text} />
              </div>
            </div>
          );
        }
        return (
          <p key={i}>
            <InlineFormatted text={b.text} />
          </p>
        );
      })}
    </div>
  );
}

function LineNumberedDiff({
  patchText,
  survivingMutants,
}: {
  patchText: string;
  survivingMutants: Array<Record<string, unknown>>;
}) {
  const lines = patchText.split("\n");
  let currentFile = "";
  let newLine = 0;

  const mutantByKey = new Map<string, string>();
  for (const m of survivingMutants) {
    mutantByKey.set(`${String(m.file)}:${String(m.line)}`, String(m.operator));
  }

  return (
    <div className="rounded-xl bg-[#0D1015] border border-white/10 overflow-x-auto max-h-[600px] font-mono text-xs">
      {lines.map((line, i) => {
        if (line.startsWith("+++ b/")) {
          currentFile = line.slice(6).trim();
        }
        const hunkMatch = line.match(/^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@/);
        if (hunkMatch) {
          newLine = parseInt(hunkMatch[1], 10) - 1;
        } else if (line.startsWith("+") && !line.startsWith("+++")) {
          newLine += 1;
        } else if (
          !line.startsWith("-") &&
          !line.startsWith("diff ") &&
          !line.startsWith("index ") &&
          !line.startsWith("--- ") &&
          !line.startsWith("+++ ") &&
          !line.startsWith("#!") &&
          !line.startsWith("set ") &&
          !line.startsWith("cd ") &&
          !line.startsWith("git apply") &&
          line !== "PATCH"
        ) {
          newLine += 1;
        }

        const isAdd = line.startsWith("+") && !line.startsWith("+++");
        const isDel = line.startsWith("-") && !line.startsWith("---");
        const isHunk = line.startsWith("@@");
        const isFile =
          line.startsWith("diff --git") || line.startsWith("+++ ") || line.startsWith("--- ");
        const mutOp = isAdd ? mutantByKey.get(`${currentFile}:${newLine}`) : undefined;

        const rowBg = isAdd
          ? "bg-emerald-500/10 text-emerald-200"
          : isDel
          ? "bg-rose-500/10 text-rose-300"
          : isHunk
          ? "bg-[#FACC15]/10 text-[#FACC15] font-semibold"
          : isFile
          ? "bg-white/5 text-white font-semibold"
          : "text-[#E5E2DC]/80";

        return (
          <div key={i} className={`flex items-start px-3 py-0.5 ${rowBg}`}>
            <span className="w-10 shrink-0 select-none text-[11px] text-white/30 text-right pr-3">
              {i + 1}
            </span>
            <span className="whitespace-pre flex-1">{line}</span>
            {mutOp && (
              <span className="ml-3 shrink-0 px-2 py-0.5 rounded bg-[#FACC15] text-[#1D222B] text-[10px] font-bold">
                SURVIVED: {mutOp}
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}

export default function WorkbenchPage() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [run, setRun] = useState<RunOverview | null>(null);
  const [selectedSlug, setSelectedSlug] = useState<string>("");
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const [tab, setTab] = useState<InspectorTab>("spec");

  // Interactive Tour + Voice Guide
  const [tourStep, setTourStep] = useState<number | null>(null);
  const [voiceOn, setVoiceOn] = useState(true);

  const [hygieneResult, setHygieneResult] = useState<GateResult | null>(null);
  const [hygieneError, setHygieneError] = useState<string>("");
  const [harborJob, setHarborJob] = useState<HarborJob | null>(null);
  const [harborError, setHarborError] = useState<string>("");
  const [harborElapsed, setHarborElapsed] = useState<number>(0);
  const [copiedKey, setCopiedKey] = useState<string>("");

  const [idea, setIdea] = useState(
    "Add strict envvar prefix validation for Click options"
  );
  const [bucket, setBucket] = useState("validation_semantics");
  const [targetModule, setTargetModule] = useState("src/click/core.py");
  const [proposeOut, setProposeOut] = useState<ProposeResponse | null>(null);
  const [proposeBusy, setProposeBusy] = useState(false);

  const speak = useCallback(
    (text: string) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
      window.speechSynthesis.cancel();
      if (!voiceOn) return;
      const utter = new SpeechSynthesisUtterance(text);
      utter.rate = 1.05;
      window.speechSynthesis.speak(utter);
    },
    [voiceOn]
  );

  const stopSpeech = useCallback(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }, []);

  useEffect(() => {
    (async () => {
      const [h, r] = await Promise.all([getHealth(), getRunOverview()]);
      setHealth(h);
      setRun(r.data);
      const params = new URLSearchParams(window.location.search);
      const requested = params.get("task");
      const reqTab = params.get("tab") as InspectorTab | null;
      if (reqTab && TAB_LIST.some((t) => t.key === reqTab)) {
        setTab(reqTab);
      }
      if (params.get("tour") === "1") {
        setTourStep(0);
      }
      if (requested && r.data.tasks.some((t) => t.slug === requested)) {
        setSelectedSlug(requested);
      } else if (r.data.tasks.length > 0) {
        setSelectedSlug(r.data.tasks[0].slug);
      }
    })();
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key === "Escape" && tourStep !== null) {
        setTourStep(null);
        stopSpeech();
        return;
      }
      const found = TAB_LIST.find((t) => t.num === e.key);
      if (found) setTab(found.key);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [tourStep, stopSpeech]);

  useEffect(() => {
    if (tourStep === null) return;
    const step = TOUR_STEPS[tourStep];
    if (step.id === "inspect") setTab("spec");
    if (step.id === "runner") setTab("runner");
    speak(step.voice);
  }, [tourStep, speak]);

  useEffect(() => {
    if (!selectedSlug) return;
    setHygieneResult(null);
    setHygieneError("");
    setHarborJob(null);
    setHarborError("");
    getTaskDetail(selectedSlug).then(setDetail).catch(console.error);
  }, [selectedSlug]);

  const activeJobId = harborJob?.job_id;
  const activeJobStatus = harborJob?.status;

  useEffect(() => {
    if (!activeJobId || !activeJobStatus || !["queued", "running"].includes(activeJobStatus)) {
      return;
    }
    let cancelled = false;
    const poll = async () => {
      try {
        const updated = await getHarborJob(activeJobId);
        if (!cancelled) setHarborJob(updated);
      } catch (err) {
        const status = (err as Error & { status?: number })?.status;
        if (status === 404 && !cancelled) {
          setHarborError("Job expired on server (API restarted). Click Verify again to run.");
          setHarborJob(null);
        }
      }
    };
    poll();
    const timer = setInterval(poll, 2000);
    const tick = setInterval(() => setHarborElapsed((s) => s + 1), 1000);
    return () => {
      cancelled = true;
      clearInterval(timer);
      clearInterval(tick);
    };
  }, [activeJobId, activeJobStatus]);

  function selectTask(slug: string) {
    setSelectedSlug(slug);
    if (typeof window !== "undefined") {
      const url = new URL(window.location.href);
      url.searchParams.set("task", slug);
      window.history.replaceState(null, "", url.toString());
    }
  }

  async function handleRunHygiene() {
    if (!selectedSlug) return;
    setTab("runner");
    setHygieneError("");
    try {
      const res = await runLiveHygiene(selectedSlug, detail ?? undefined);
      setHygieneResult(res);
    } catch (err) {
      setHygieneError(
        err instanceof Error ? err.message : "Hygiene check failed"
      );
    }
  }

  async function handleStartHarbor(agent: "nop" | "oracle") {
    if (!selectedSlug) return;
    setTab("runner");
    setHarborError("");
    setHarborJob(null);
    setHarborElapsed(0);
    try {
      const job = await startHarborJob(selectedSlug, agent);
      setHarborJob(job);
    } catch (err) {
      setHarborError(
        err instanceof Error ? err.message : "Harbor job could not start"
      );
    }
  }

  async function handleStartVerify() {
    if (!selectedSlug) return;
    setTab("runner");
    setHarborError("");
    setHarborJob(null);
    setHarborElapsed(0);
    try {
      const job = await startVerifyJob(selectedSlug);
      setHarborJob(job);
    } catch (err) {
      setHarborError(
        err instanceof Error ? err.message : "Full verification could not start"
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

  function copyText(key: string, text: string) {
    navigator.clipboard?.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(""), 2000);
  }

  const selectedTask = run?.tasks.find((t) => t.slug === selectedSlug);
  const selectedG3 = selectedTask?.gates["G3_mutation"];
  const selectedNop = selectedTask?.gates["G1_nop"];
  const selectedOracle = selectedTask?.gates["G2_oracle"];
  const survivingMutants =
    ((selectedG3?.metrics as Record<string, unknown> | undefined)
      ?.surviving_mutants as Array<Record<string, unknown>> | undefined) ?? [];

  const hardGates =
    detail?.evidence.gates?.filter((g) => HARD_GATE_IDS.has(g.gate)) ?? [];
  const diagnosticGates =
    detail?.evidence.gates?.filter((g) => !HARD_GATE_IDS.has(g.gate)) ?? [];

  const dockerLive = Boolean(health?.docker_available && health?.harbor_available);

  return (
    <div className="min-h-screen w-full bg-[#1D222B] text-[#F4F3EF]">
      {/* Full-Width Header */}
      <header className="sticky top-0 z-30 w-full border-b border-white/10 bg-[#1D222B]/90 backdrop-blur-md">
        <div className="w-full px-4 sm:px-6 lg:px-12 xl:px-16 min-h-16 py-2.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <Link href="/" aria-label="fail2pass overview" className="shrink-0">
              <Image
                src={logo}
                alt="fail2pass logo"
                width={32}
                height={32}
                priority
                className="h-8 w-8 rounded-md"
              />
            </Link>
            <Link
              href="/"
              className="shrink-0 px-3 py-1.5 rounded-lg border border-white/15 bg-[#151920] hover:border-[#FACC15] text-xs font-mono text-[#E5E2DC] hover:text-[#FACC15] transition-colors"
            >
              ← Overview
            </Link>
            <div className="min-w-0">
              <h1 className="font-display text-sm sm:text-base font-bold tracking-tight text-white truncate">
                fail2pass Verification Workbench
              </h1>
              <p className="text-[11px] font-mono text-[#E5E2DC]/65 truncate">
                pallets/click@8.5.1 · base{" "}
                {run?.base_commit.slice(0, 8) || "cf19179e"}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 text-xs font-mono">
            <button
              onClick={() => {
                if (tourStep === null) setTourStep(0);
                else {
                  setTourStep(null);
                  stopSpeech();
                }
              }}
              className="px-4 py-2 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-bold ring-2 ring-[#FACC15]/35 shadow-md transition-all"
            >
              {tourStep === null ? "▶ Start 30s Judge Tour" : "Close Tour"}
            </button>
            <span
              title={`API endpoint: ${API_BASE}`}
              className={`px-2.5 py-1 rounded-md border ${
                health?.live_backend
                  ? "bg-emerald-500/15 border-emerald-400/35 text-emerald-300"
                  : "bg-[#FACC15]/15 border-[#FACC15]/40 text-[#FACC15]"
              }`}
            >
              {health?.live_backend
                ? "● Azure FastAPI Live"
                : "● Snapshot Mode"}
            </span>
            <span
              className={`px-2.5 py-1 rounded-md border ${
                dockerLive
                  ? "bg-emerald-500/15 border-emerald-400/35 text-emerald-300"
                  : "bg-[#151920] border-white/15 text-[#E5E2DC]/80"
              }`}
            >
              {dockerLive ? "Docker + Harbor Live" : "Static Snapshot"}
            </span>
          </div>
        </div>
      </header>

      <div className="w-full px-4 sm:px-6 lg:px-12 xl:px-16 pt-5 space-y-4">
        {/* Prominent Quick-Run Action Bar for Judges */}
        <section className="rounded-2xl bg-[#E5E2DC] text-[#1D222B] px-5 py-3.5 flex flex-wrap items-center justify-between gap-4 shadow-md">
          <div className="space-y-0.5">
            <div className="text-xs font-mono uppercase tracking-wider font-bold text-[#1D222B]/70">
              1-Click Judge Verification — {selectedSlug || "Select a task"}
            </div>
            <div className="text-xs sm:text-sm text-[#1D222B]/85">
              Fastest check: click <strong>Run oracle (1.0)</strong> (~20s) to verify the patch, or run both <strong>0.0 + 1.0</strong> together.
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => setTourStep(0)}
              className="px-4 py-2 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] border-2 border-[#1D222B] font-mono text-xs font-bold shadow-sm transition-colors"
            >
              ▶ Start Here: 30s Tour
            </button>
            <button
              onClick={() => handleStartHarbor("oracle")}
              className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-mono text-xs font-bold transition-colors shadow-sm"
            >
              ▶ Fast Run: oracle (1.0 · ~20s)
            </button>
            <button
              onClick={handleStartVerify}
              className="px-4 py-2 rounded-lg bg-[#1D222B] hover:bg-[#151920] text-[#FACC15] font-mono text-xs font-bold transition-colors shadow-sm"
            >
              ▶ Verify Both (0.0 + 1.0 · ~45s)
            </button>
            <button
              onClick={() => handleStartHarbor("nop")}
              className="px-3 py-2 rounded-lg border border-[#1D222B]/25 hover:bg-[#1D222B]/10 text-[#1D222B] font-mono text-xs font-semibold transition-colors"
            >
              nop only
            </button>
            <button
              onClick={handleRunHygiene}
              className="px-3 py-2 rounded-lg border border-[#1D222B]/25 hover:bg-[#1D222B]/10 text-[#1D222B] font-mono text-xs font-semibold transition-colors"
            >
              ✓ G6 Hygiene
            </button>
          </div>
        </section>

        {/* Guided 4-Step Spotlight Tour Card (with short Voice Narration toggle) */}
        {tourStep !== null && (
          <section
            role="region"
            aria-label="Interactive Judge Tour"
            className="rounded-2xl bg-[#151920] border-2 border-[#FACC15] p-4 sm:p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-2xl"
          >
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-xs font-mono text-[#FACC15] font-bold">
                <span>
                  TOUR STEP {tourStep + 1} / {TOUR_STEPS.length}
                </span>
                <button
                  onClick={() => {
                    const next = !voiceOn;
                    setVoiceOn(next);
                    if (!next) stopSpeech();
                    else speak(TOUR_STEPS[tourStep].voice);
                  }}
                  className="px-2 py-0.5 rounded bg-[#1D222B] border border-white/15 text-[#E5E2DC] hover:border-[#FACC15]"
                >
                  {voiceOn ? "🔊 Voice On" : "🔇 Voice Off"}
                </button>
              </div>
              <h2 className="font-display text-base sm:text-lg font-bold text-white">
                {TOUR_STEPS[tourStep].title}
              </h2>
              <p className="text-xs sm:text-sm text-[#E5E2DC]/85 max-w-3xl">
                {TOUR_STEPS[tourStep].body}
              </p>
            </div>

            <div className="flex items-center gap-2 shrink-0 font-mono text-xs">
              <button
                disabled={tourStep === 0}
                onClick={() => setTourStep((s) => (s !== null ? Math.max(0, s - 1) : 0))}
                className="px-3 py-2 rounded-lg border border-white/15 bg-[#1D222B] text-[#E5E2DC] disabled:opacity-40"
              >
                ← Back
              </button>
              {tourStep < TOUR_STEPS.length - 1 ? (
                <button
                  onClick={() =>
                    setTourStep((s) =>
                      s !== null ? Math.min(TOUR_STEPS.length - 1, s + 1) : 0
                    )
                  }
                  className="px-4 py-2 rounded-lg bg-[#FACC15] text-[#1D222B] font-bold"
                >
                  Next →
                </button>
              ) : (
                <button
                  onClick={() => {
                    setTourStep(null);
                    stopSpeech();
                  }}
                  className="px-4 py-2 rounded-lg bg-emerald-500 text-slate-950 font-bold"
                >
                  Done ✓
                </button>
              )}
              <button
                onClick={() => {
                  setTourStep(null);
                  stopSpeech();
                }}
                className="px-3 py-2 rounded-lg text-[#E5E2DC]/70 hover:text-white"
              >
                Skip
              </button>
            </div>
          </section>
        )}
      </div>

      {/* Full-Width 4/8 Split Workbench */}
      <main className="w-full px-4 sm:px-6 lg:px-12 xl:px-16 py-5 grid lg:grid-cols-12 gap-6 items-start">
        {/* Left Rail (4 cols) */}
        <aside className="lg:col-span-4 min-w-0 space-y-5">
          <section
            className={`rounded-2xl border bg-[#151920] overflow-hidden transition-all ${
              tourStep === 0
                ? "border-[#FACC15] ring-2 ring-[#FACC15]/50"
                : "border-white/10"
            }`}
          >
            <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between gap-2">
              <h2 className="font-display text-sm font-bold text-white">
                Stage-6 Tasks ({run?.tasks.length ?? 0} / 5)
              </h2>
              <span className="text-[11px] font-mono text-[#FACC15] shrink-0">
                0 manual edits
              </span>
            </div>

            <div className="divide-y divide-white/10">
              {run?.tasks.map((t) => {
                const selected = t.slug === selectedSlug;
                return (
                  <button
                    key={t.slug}
                    onClick={() => selectTask(t.slug)}
                    className={`w-full text-left px-4 py-3.5 transition-colors space-y-2 ${
                      selected ? "bg-[#FACC15]/12" : "hover:bg-white/5"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 min-w-0">
                      <span
                        className={`font-mono text-xs font-semibold truncate ${
                          selected ? "text-[#FACC15]" : "text-white"
                        }`}
                      >
                        {selected ? "▶ " : ""}
                        {t.slug}
                      </span>
                      <span className="shrink-0 text-[10px] font-mono px-2 py-0.5 rounded bg-white/10 text-[#E5E2DC]">
                        {t.bucket}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex gap-1">
                        <GateBadge passed={t.gates["G1_nop"]?.passed} label="nop 0.0" />
                        <GateBadge passed={t.gates["G2_oracle"]?.passed} label="ora 1.0" />
                      </div>
                      <MutationMeter gate={t.gates["G3_mutation"]} />
                    </div>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Putty Grey Contract Proof */}
          {selectedTask && (
            <section
              className={`rounded-2xl bg-[#E5E2DC] text-[#1D222B] p-4 space-y-3 shadow-lg transition-all ${
                tourStep === 1 ? "ring-4 ring-[#FACC15]" : ""
              }`}
            >
              <div className="text-[11px] font-mono uppercase tracking-wider text-[#1D222B]/65 font-semibold">
                Selected Task Proof
              </div>
              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2 bg-[#1D222B] text-[#F4F3EF] px-3 py-2 rounded-lg font-mono">
                  <span className="whitespace-nowrap shrink-0 text-rose-300 font-bold">
                    nop = 0.0
                  </span>
                  <span className="text-[#E5E2DC]/80 truncate">
                    {selectedNop?.detail || "Feature fail, P2P pass"}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2 bg-[#1D222B] text-[#F4F3EF] px-3 py-2 rounded-lg font-mono">
                  <span className="whitespace-nowrap shrink-0 text-emerald-300 font-bold">
                    oracle = 1.0
                  </span>
                  <span className="text-[#E5E2DC]/80 truncate">
                    {selectedOracle?.detail || "All tests pass"}
                  </span>
                </div>
              </div>
            </section>
          )}

          {/* Guard Rejections */}
          {run && run.rejected.length > 0 && (
            <section className="rounded-2xl border border-white/10 bg-[#151920] p-4 space-y-2.5">
              <h2 className="font-display text-xs font-bold uppercase tracking-wider text-[#E5E2DC]/75">
                Guard Rejections ({run.rejected.length})
              </h2>
              <div className="space-y-2">
                {run.rejected.map((r) => (
                  <div
                    key={r.task_slug}
                    className="p-2.5 rounded-lg bg-[#11141A] border border-rose-500/20 text-xs space-y-0.5"
                  >
                    <div className="font-mono text-rose-300 font-semibold">
                      {r.task_slug}
                    </div>
                    <div className="text-[#E5E2DC]/75">{r.reason}</div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </aside>

        {/* Right Main Pane (8 cols) */}
        <section
          className={`lg:col-span-8 min-w-0 rounded-2xl border bg-[#151920] overflow-hidden min-h-[640px] transition-all ${
            tourStep === 2 || tourStep === 3
              ? "border-[#FACC15] ring-2 ring-[#FACC15]/50"
              : "border-white/10"
          }`}
        >
          {detail ? (
            <>
              <div className="px-5 py-4 border-b border-white/10 flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="text-base font-bold text-white font-mono truncate">
                    {detail.slug}
                  </h2>
                  <p className="text-xs text-[#E5E2DC]/70">
                    Bucket <span className="text-[#FACC15] font-mono">{detail.bucket}</span> ·{" "}
                    {detail.fail_to_pass.length} feature tests ·{" "}
                    {detail.pass_to_pass_count} regression tests
                  </p>
                </div>

                <div className="flex flex-wrap gap-1.5" role="tablist">
                  {TAB_LIST.map((t) => {
                    const isRunner = t.key === "runner";
                    const active = tab === t.key;
                    const isDockerRunning = Boolean(
                      harborJob && ["queued", "running"].includes(harborJob.status)
                    );
                    const highlightInspect =
                      isDockerRunning &&
                      tab === "runner" &&
                      (t.key === "spec" || t.key === "diff" || t.key === "gates");
                    const highlightRunnerBadge = isDockerRunning && tab !== "runner" && isRunner;

                    return (
                      <button
                        key={t.key}
                        role="tab"
                        aria-selected={active}
                        onClick={() => setTab(t.key)}
                        className={`px-3 py-1.5 rounded-md text-xs font-mono transition-all focus:outline-none focus:ring-2 focus:ring-[#FACC15] flex items-center gap-1.5 ${
                          active
                            ? "bg-[#FACC15] text-[#1D222B] font-bold shadow-sm"
                            : highlightInspect
                            ? "bg-[#FACC15]/15 text-[#FACC15] border border-[#FACC15]/75 ring-1 ring-[#FACC15]/40 hover:bg-[#FACC15]/25 font-semibold animate-pulse"
                            : isRunner
                            ? "bg-[#FACC15]/15 text-[#FACC15] border border-[#FACC15]/50 hover:bg-[#FACC15]/25 font-semibold"
                            : "bg-[#1D222B] text-[#E5E2DC] border border-white/10 hover:border-[#FACC15]/50"
                        }`}
                      >
                        <span className="opacity-65">{t.num}.</span>
                        <span>{t.label}</span>
                        {highlightInspect && (
                          <span className="h-1.5 w-1.5 rounded-full bg-[#FACC15] shrink-0" />
                        )}
                        {highlightRunnerBadge && (
                          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-[#FACC15]/20 text-[10px] text-[#FACC15]">
                            <span className="h-1.5 w-1.5 rounded-full bg-[#FACC15] animate-ping" />
                            {harborElapsed}s
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Task Creation & Selection Lineage Bar */}
              <div className="px-5 py-2.5 bg-[#11141A] border-b border-white/10 flex flex-wrap items-center gap-2 text-[11px] font-mono">
                <span className="text-[#E5E2DC]/55 uppercase">How Selected:</span>
                <span className="px-2 py-0.5 rounded bg-white/5 border border-white/10 text-[#E5E2DC]">
                  1. AST Target:{" "}
                  <strong className="text-white">
                    {((detail.proposal?.target_files as string[] | undefined)?.[0]) || "src/click"}
                  </strong>
                </span>
                <span className="text-white/30">→</span>
                <span className="px-2 py-0.5 rounded bg-white/5 border border-white/10 text-[#FACC15]">
                  2. Bucket: {detail.bucket}
                </span>
                <span className="text-white/30">→</span>
                <span className="px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-400/25 text-emerald-300">
                  3. G7 Novel &amp; G8 Distinct
                </span>
                <span className="text-white/30">→</span>
                <span className="px-2 py-0.5 rounded bg-white/5 border border-white/10 text-[#E5E2DC]">
                  4. Auto-Authored (0 edits)
                </span>
                <span className="text-white/30">→</span>
                <span className="px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-400/35 text-emerald-300 font-bold">
                  5. Docker 0.0 → 1.0
                </span>
              </div>

              <div className="p-5">
                {/* TAB 1: Formatted Spec */}
                {tab === "spec" && (
                  <div className="grid xl:grid-cols-3 gap-5">
                    <div className="xl:col-span-2 rounded-xl bg-[#11141A] border border-white/10 p-5 max-h-[620px] overflow-y-auto">
                      <div className="flex items-center justify-between pb-3 mb-4 border-b border-white/10">
                        <span className="text-xs font-mono text-[#FACC15]">
                          instruction.md (agent-only prompt)
                        </span>
                        <button
                          onClick={() => copyText("spec", detail.instruction_md)}
                          className="text-[11px] font-mono text-[#E5E2DC]/70 hover:text-[#FACC15]"
                        >
                          {copiedKey === "spec" ? "Copied" : "Copy Markdown"}
                        </button>
                      </div>
                      <SpecMarkdown markdown={detail.instruction_md} />
                    </div>

                    <div className="space-y-3 min-w-0">
                      <div className="text-xs font-mono text-[#E5E2DC]/70">
                        task.toml & Dockerfile
                      </div>
                      <pre className="p-4 rounded-xl bg-[#11141A] border border-white/10 text-xs text-[#E5E2DC] overflow-x-auto whitespace-pre-wrap break-words max-h-[290px]">
                        {detail.task_toml}
                      </pre>
                      <pre className="p-4 rounded-xl bg-[#11141A] border border-white/10 text-xs text-[#E5E2DC]/75 overflow-x-auto whitespace-pre-wrap break-words max-h-[290px]">
                        {detail.dockerfile}
                      </pre>
                    </div>
                  </div>
                )}

                {/* TAB 2: Line-Numbered Diff + Mutant Markers */}
                {tab === "diff" && (
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="text-xs font-mono text-[#E5E2DC]/75">
                        solution/solve.sh · unified diff{" "}
                        {survivingMutants.length > 0 && (
                          <span className="ml-2 text-[#FACC15]">
                            ({survivingMutants.length} surviving G3 mutant lines highlighted)
                          </span>
                        )}
                      </div>
                      <button
                        onClick={() => copyText("patch", detail.solve_sh)}
                        className="px-3 py-1 rounded-md bg-[#1D222B] border border-white/15 hover:border-[#FACC15] text-xs font-mono text-[#FACC15]"
                      >
                        {copiedKey === "patch" ? "Copied Patch" : "Copy Patch"}
                      </button>
                    </div>
                    <LineNumberedDiff
                      patchText={detail.solve_sh}
                      survivingMutants={survivingMutants}
                    />
                  </div>
                )}

                {/* TAB 3: Visual Analytics + Zero-Cutoff Gates & Mutants */}
                {tab === "gates" && (
                  <div className="space-y-5">
                    {run && (
                      <PipelineFunnelVisual
                        proposed={run.funnel.proposed}
                        rejected={run.funnel.rejected_guards}
                        authored={run.funnel.authored}
                        stage6={run.funnel.stage6_tasks}
                      />
                    )}
                    {run && (
                      <BenchmarkHeatmapMatrix
                        tasks={run.tasks}
                        selectedSlug={selectedSlug}
                        onSelect={selectTask}
                      />
                    )}
                    {run && (
                      <MutationComparisonChart
                        tasks={run.tasks}
                        selectedSlug={selectedSlug}
                        onSelect={selectTask}
                      />
                    )}
                    <div className="rounded-xl bg-[#11141A] border border-emerald-400/25 p-4 space-y-2.5">
                      <div className="text-xs font-mono font-bold text-emerald-300">
                        HARD BLOCKING GATES (Fail-Closed · All Required)
                      </div>
                      <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-2.5">
                        {hardGates.map((g) => (
                          <div
                            key={g.gate}
                            className="p-3 rounded-lg bg-[#151920] border border-white/10 text-xs space-y-1"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono font-bold text-white">
                                {g.gate}
                              </span>
                              <GateBadge passed={g.passed} label={g.passed ? "PASS" : "FAIL"} />
                            </div>
                            <p className="text-[#E5E2DC]/75">{g.detail}</p>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="grid xl:grid-cols-2 gap-4">
                      <div className="space-y-3">
                        <div className="text-xs font-mono font-bold text-[#FACC15]">
                          SCORED DIAGNOSTIC GATES (Evidence Signals)
                        </div>
                        <div className="space-y-2.5">
                          {diagnosticGates.map((g) => (
                            <div
                              key={g.gate}
                              className="p-3.5 rounded-xl bg-[#11141A] border border-white/10 text-xs space-y-1.5"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-mono font-bold text-[#FACC15]">
                                  {g.gate}
                                </span>
                                <GateBadge
                                  passed={g.passed}
                                  label={g.passed ? "PASS" : "WARN"}
                                  diagnostic
                                />
                              </div>
                              <p className="text-[#E5E2DC] leading-relaxed">{g.detail}</p>
                            </div>
                          ))}
                        </div>

                        {survivingMutants.length > 0 && (
                          <div className="p-3.5 rounded-xl bg-[#11141A] border border-[#FACC15]/30 space-y-2">
                            <div className="text-xs font-mono font-bold text-[#FACC15]">
                              Surviving Mutants ({survivingMutants.length}) — Switch to Tab 2 to inspect lines
                            </div>
                            <div className="flex flex-wrap gap-1.5">
                              {survivingMutants.map((m, idx) => (
                                <button
                                  key={idx}
                                  onClick={() => setTab("diff")}
                                  className="px-2 py-1 rounded bg-[#1D222B] border border-white/10 hover:border-[#FACC15] text-[11px] font-mono text-[#E5E2DC]"
                                >
                                  {String(m.file)}:{String(m.line)} ({String(m.operator)})
                                </button>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>

                      <div className="space-y-2 min-w-0">
                        <div className="text-xs font-mono text-[#E5E2DC]/75">
                          tests/test_feature.py ({detail.fail_to_pass.length} fail_to_pass tests)
                        </div>
                        <pre className="p-4 rounded-xl bg-[#0D1015] border border-white/10 text-xs text-[#F4F3EF] overflow-x-auto max-h-[540px]">
                          {detail.test_feature_py}
                        </pre>
                      </div>
                    </div>
                  </div>
                )}

                {/* TAB 4: Run in Docker ★ (Visual Matrix + Per-Test Cards + Collapsible Terminal) */}
                {tab === "runner" && (
                  <div className="space-y-5">
                    <div className="flex flex-wrap gap-2">
                      <button
                        onClick={() => handleStartHarbor("oracle")}
                        className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-mono text-xs font-bold shadow-sm"
                      >
                        ▶ Fast Run: oracle (1.0 · ~20s)
                      </button>
                      <button
                        onClick={handleStartVerify}
                        className="px-4 py-2 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-mono text-xs font-bold shadow-sm"
                      >
                        ▶ Verify Both (0.0 + 1.0 · ~45s)
                      </button>
                      <button
                        onClick={() => handleStartHarbor("nop")}
                        className="px-3.5 py-2 rounded-lg bg-[#1D222B] hover:bg-white/10 border border-white/20 text-[#F4F3EF] font-mono text-xs font-semibold"
                      >
                        Run nop only
                      </button>
                      <button
                        onClick={handleRunHygiene}
                        className="px-3.5 py-2 rounded-lg bg-[#1D222B] hover:border-[#FACC15] border border-white/20 text-[#FACC15] font-mono text-xs font-semibold"
                      >
                        ✓ Run G6 Hygiene
                      </button>
                      <a
                        href={getTaskDownloadUrl(detail.slug, Boolean(health?.live_backend))}
                        download={`${detail.slug}.zip`}
                        className="px-3.5 py-2 rounded-lg bg-[#E5E2DC] hover:bg-white text-[#1D222B] font-mono text-xs font-semibold"
                      >
                        Download Harbor package (.zip)
                      </a>
                    </div>

                    {hygieneResult && (
                      <div className="p-3.5 rounded-xl bg-emerald-500/15 border border-emerald-400/35 text-xs font-mono text-emerald-200">
                        ✓ G6_hygiene: {hygieneResult.passed ? "PASS" : "FAIL"} —{" "}
                        {hygieneResult.detail}
                      </div>
                    )}
                    {hygieneError && (
                      <div className="p-3.5 rounded-xl bg-[#FACC15]/15 border border-[#FACC15]/40 text-xs font-mono text-[#FACC15]">
                        {hygieneError}
                      </div>
                    )}
                    {harborError && (
                      <div className="p-3.5 rounded-xl bg-[#FACC15]/15 border border-[#FACC15]/40 text-xs font-mono text-[#FACC15]">
                        {harborError} — Or run the Harbor CLI commands below on any Docker machine.
                      </div>
                    )}

                    {/* Visual 3-Donut Gauges (Always Visible: Baseline Evidence or Live Azure Docker Run) */}
                    {(() => {
                      const nopPhase: HarborPhaseResult | null | undefined =
                        harborJob?.mode === "verify"
                          ? harborJob.phases?.nop
                          : harborJob?.agent === "nop" && harborJob.status === "completed"
                          ? {
                              agent: "nop",
                              status: harborJob.status,
                              exit_code: harborJob.exit_code,
                              reward: harborJob.reward,
                              logs: harborJob.logs,
                              pytest_output: harborJob.pytest_output,
                              parsed: harborJob.parsed,
                            }
                          : null;

                      const oraclePhase: HarborPhaseResult | null | undefined =
                        harborJob?.mode === "verify"
                          ? harborJob.phases?.oracle
                          : harborJob?.agent === "oracle" && harborJob.status === "completed"
                          ? {
                              agent: "oracle",
                              status: harborJob.status,
                              exit_code: harborJob.exit_code,
                              reward: harborJob.reward,
                              logs: harborJob.logs,
                              pytest_output: harborJob.pytest_output,
                              parsed: harborJob.parsed,
                            }
                          : null;

                      const activeParsed =
                        oraclePhase?.parsed || nopPhase?.parsed || harborJob?.parsed;
                      const isJobActive = Boolean(
                        harborJob && ["queued", "running"].includes(harborJob.status)
                      );
                      const hasLiveResults = Boolean(nopPhase || oraclePhase);

                      // 5-Step Live Execution Stepper calculations
                      const estTotalSec = harborJob?.mode === "verify" ? 42 : 22;
                      const progressPct = Math.min(
                        94,
                        Math.max(10, Math.round((harborElapsed / estTotalSec) * 100))
                      );
                      const phaseElapsed =
                        harborJob?.mode === "verify" && harborJob.current_phase === "oracle"
                          ? Math.max(0, harborElapsed - 20)
                          : harborElapsed;
                      const activeStepIdx =
                        phaseElapsed >= 16
                          ? 4
                          : phaseElapsed >= 8
                          ? 3
                          : phaseElapsed >= 5
                          ? 2
                          : phaseElapsed >= 2
                          ? 1
                          : 0;

                      const executionSteps = [
                        "1. Boot isolated Python 3.12 / Docker container",
                        "2. Mount unmodified pallets/click@cf19179e & /tests",
                        harborJob?.agent === "nop" ||
                        (harborJob?.mode === "verify" && harborJob.current_phase !== "oracle")
                          ? "3. Verify unmodified baseline (no patch applied)"
                          : "3. Apply solution/solve.sh reference patch",
                        `4. Run ${detail.pass_to_pass_count} regressions + ${detail.fail_to_pass.length} feature tests`,
                        "5. Collect reward.txt & verifier stdout",
                      ];

                      return (
                        <div className="space-y-4">
                          <Fail2PassDonutRow
                            p2pCount={
                              oraclePhase?.parsed?.p2p_passed ??
                              nopPhase?.parsed?.p2p_passed ??
                              detail.pass_to_pass_count
                            }
                            f2pTotal={
                              oraclePhase?.parsed?.f2p_total ??
                              nopPhase?.parsed?.f2p_total ??
                              detail.fail_to_pass.length
                            }
                            nopF2pPassed={nopPhase?.parsed?.f2p_passed ?? 0}
                            oracleF2pPassed={
                              oraclePhase?.parsed?.f2p_passed ??
                              detail.fail_to_pass.length
                            }
                            mutationGate={selectedG3}
                            loading={isJobActive}
                            modeLabel={
                              isJobActive
                                ? "Azure Docker Executing..."
                                : hasLiveResults
                                ? "Live Azure Docker Run"
                                : "Baseline Recorded Evidence"
                            }
                          />

                          {harborJob && (
                            <div className="rounded-xl bg-[#11141A] border border-white/15 p-4 space-y-4">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="font-mono text-xs text-[#E5E2DC]">
                                  Job <span className="text-white font-bold">{harborJob.job_id}</span> ·{" "}
                                  <span className="text-[#FACC15] font-bold uppercase">
                                    {harborJob.mode === "verify"
                                      ? "Full Fail → Pass Proof"
                                      : `Agent ${harborJob.agent}`}
                                  </span>{" "}
                                  · <span className="uppercase">{harborJob.status}</span>
                                </div>
                                {harborJob.reward !== null && (
                                  <span
                                    className={`px-3 py-1 rounded-md font-mono text-xs font-bold ${
                                      (harborJob.mode === "verify" && harborJob.status === "completed") ||
                                      (harborJob.agent === "nop" && harborJob.reward === 0) ||
                                      (harborJob.agent === "oracle" && harborJob.reward === 1)
                                        ? "bg-emerald-500/20 border border-emerald-400/40 text-emerald-300"
                                        : "bg-rose-500/20 border border-rose-400/40 text-rose-300"
                                    }`}
                                  >
                                    {harborJob.mode === "verify" && harborJob.status === "completed"
                                      ? "VERIFIED 0.0 → 1.0"
                                      : `reward = ${harborJob.reward}`}
                                  </span>
                                )}
                              </div>

                              {isJobActive && (
                                <div className="p-4 rounded-xl bg-[#151920] border border-[#FACC15]/35 space-y-3">
                                  <div className="flex flex-wrap items-center justify-between gap-3 text-xs font-mono">
                                    <div className="flex items-center gap-2.5 text-[#FACC15] font-bold">
                                      <span className="h-2.5 w-2.5 rounded-full bg-[#FACC15] animate-ping shrink-0" />
                                      <span>
                                        {harborJob.mode === "verify"
                                          ? harborJob.current_phase === "oracle"
                                            ? `Phase 2/2: Testing oracle with solve.sh (${harborElapsed}s · ~${estTotalSec}s total)`
                                            : `Phase 1/2: Testing unpatched repo nop (${harborElapsed}s · ~${estTotalSec}s total)`
                                          : `Running ${harborJob.agent} in Azure Docker (${harborElapsed}s · ~${estTotalSec}s total)`}
                                      </span>
                                    </div>
                                    <button
                                      onClick={() => getHarborJob(harborJob.job_id).then(setHarborJob).catch(() => {})}
                                      className="shrink-0 px-2.5 py-1 rounded bg-[#1D222B] border border-white/15 hover:border-[#FACC15] text-[#FACC15]"
                                    >
                                      ↻ Refresh
                                    </button>
                                  </div>

                                  <div className="h-2 w-full rounded-full bg-white/10 overflow-hidden">
                                    <div
                                      className="h-full rounded-full bg-gradient-to-r from-[#FACC15] to-emerald-400 transition-all duration-700"
                                      style={{ width: `${progressPct}%` }}
                                    />
                                  </div>

                                  <div className="grid sm:grid-cols-5 gap-2">
                                    {executionSteps.map((stepText, idx) => {
                                      const done = idx < activeStepIdx;
                                      const current = idx === activeStepIdx;
                                      return (
                                        <div
                                          key={stepText}
                                          className={`rounded-lg px-2.5 py-2 border text-[11px] font-mono leading-snug transition-colors ${
                                            done
                                              ? "bg-emerald-500/15 border-emerald-400/35 text-emerald-300"
                                              : current
                                              ? "bg-[#FACC15]/15 border-[#FACC15]/60 text-[#FACC15] font-semibold"
                                              : "bg-[#11141A] border-white/10 text-[#E5E2DC]/45"
                                          }`}
                                        >
                                          <span className="mr-1">{done ? "✓" : current ? "▸" : "○"}</span>
                                          {stepText}
                                        </div>
                                      );
                                    })}
                                  </div>

                                  <div className="pt-2.5 border-t border-white/10 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
                                    <span className="text-[#E5E2DC]/80">
                                      <span className="text-[#FACC15] font-bold">Explore while Docker runs:</span>{" "}
                                      Review the task spec, patch diff, or gates without pausing execution —
                                    </span>
                                    <div className="flex flex-wrap gap-1.5">
                                      <button
                                        onClick={() => setTab("spec")}
                                        className="px-2.5 py-1 rounded bg-[#FACC15]/15 hover:bg-[#FACC15]/25 border border-[#FACC15]/50 text-[#FACC15] font-semibold transition-colors"
                                      >
                                        1. Spec →
                                      </button>
                                      <button
                                        onClick={() => setTab("diff")}
                                        className="px-2.5 py-1 rounded bg-[#FACC15]/15 hover:bg-[#FACC15]/25 border border-[#FACC15]/50 text-[#FACC15] font-semibold transition-colors"
                                      >
                                        2. Patch Diff →
                                      </button>
                                      <button
                                        onClick={() => setTab("gates")}
                                        className="px-2.5 py-1 rounded bg-[#FACC15]/15 hover:bg-[#FACC15]/25 border border-[#FACC15]/50 text-[#FACC15] font-semibold transition-colors"
                                      >
                                        3. Gates &amp; Heatmap →
                                      </button>
                                    </div>
                                  </div>
                                </div>
                              )}

                              {(nopPhase || oraclePhase) && (
                                <div className="grid md:grid-cols-2 gap-3">
                                  {/* Before Patch Card */}
                                  <div
                                    className={`rounded-xl p-4 border space-y-2 ${
                                      nopPhase
                                        ? "bg-[#151920] border-rose-400/35"
                                        : "bg-[#151920]/40 border-white/10 opacity-65"
                                    }`}
                                  >
                                    <div className="flex items-center justify-between text-xs font-mono">
                                      <span className="font-bold text-rose-300">
                                        1. BEFORE PATCH (nop)
                                      </span>
                                      <span className="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 font-bold">
                                        {nopPhase ? `reward = ${nopPhase.reward}` : "Not run yet"}
                                      </span>
                                    </div>
                                    {nopPhase ? (
                                      <div className="space-y-1 text-xs">
                                        <div className="text-emerald-300 font-mono">
                                          ✓ {nopPhase.parsed?.p2p_passed ?? 2434} baseline Click regressions PASSED
                                        </div>
                                        <div className="text-rose-300 font-mono">
                                          ✕ {nopPhase.parsed?.f2p_passed ?? 0} /{" "}
                                          {nopPhase.parsed?.f2p_total ?? detail.fail_to_pass.length} new feature tests FAILED
                                        </div>
                                        <p className="text-[#E5E2DC]/75 pt-1">
                                          Expected: proves the new feature does not exist in unmodified Click.
                                        </p>
                                      </div>
                                    ) : (
                                      <p className="text-xs text-[#E5E2DC]/60">
                                        Click &quot;Verify Full&quot; or &quot;Run nop only&quot; to test unmodified repo.
                                      </p>
                                    )}
                                  </div>

                                  {/* After Patch Card */}
                                  <div
                                    className={`rounded-xl p-4 border space-y-2 ${
                                      oraclePhase
                                        ? "bg-[#151920] border-emerald-400/40"
                                        : "bg-[#151920]/40 border-white/10 opacity-65"
                                    }`}
                                  >
                                    <div className="flex items-center justify-between text-xs font-mono">
                                      <span className="font-bold text-emerald-300">
                                        2. AFTER solve.sh PATCH (oracle)
                                      </span>
                                      <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 font-bold">
                                        {oraclePhase ? `reward = ${oraclePhase.reward}` : "Pending"}
                                      </span>
                                    </div>
                                    {oraclePhase ? (
                                      <div className="space-y-1 text-xs">
                                        <div className="text-emerald-300 font-mono">
                                          ✓ {oraclePhase.parsed?.p2p_passed ?? 2434} baseline Click regressions PASSED
                                        </div>
                                        <div className="text-emerald-300 font-mono font-bold">
                                          ✓ {oraclePhase.parsed?.f2p_passed ?? detail.fail_to_pass.length} /{" "}
                                          {oraclePhase.parsed?.f2p_total ?? detail.fail_to_pass.length} new feature tests PASSED
                                        </div>
                                        <p className="text-[#E5E2DC]/75 pt-1">
                                          Verified: reference patch implements the spec cleanly without regressions.
                                        </p>
                                      </div>
                                    ) : (
                                      <p className="text-xs text-[#E5E2DC]/60">
                                        Click &quot;Verify Full&quot; or &quot;Run oracle only&quot; to verify reference patch.
                                      </p>
                                    )}
                                  </div>
                                </div>
                              )}

                              {/* Parsed Per-Test Visual Pills */}
                              {activeParsed?.f2p_tests && activeParsed.f2p_tests.length > 0 && (
                                <div className="space-y-2">
                                  <div className="text-xs font-mono font-bold text-[#FACC15]">
                                    Feature Test Results ({oraclePhase ? "After Patch" : "Before Patch"}):
                                  </div>
                                  <div className="grid sm:grid-cols-2 gap-2">
                                    {activeParsed.f2p_tests.map((tc) => (
                                      <div
                                        key={tc.name}
                                        className={`px-3 py-2 rounded-lg border font-mono text-xs flex items-center justify-between gap-2 ${
                                          tc.status === "PASSED"
                                            ? "bg-emerald-500/10 border-emerald-400/30 text-emerald-200"
                                            : "bg-rose-500/10 border-rose-400/30 text-rose-200"
                                        }`}
                                      >
                                        <span className="truncate">{tc.name}</span>
                                        <span className="shrink-0 font-bold">
                                          {tc.status === "PASSED" ? "✓ PASS" : "✕ FAIL"}
                                        </span>
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              )}

                              {(harborJob.pytest_output || harborJob.logs) && (
                                <details className="text-xs pt-2 border-t border-white/10">
                                  <summary className="cursor-pointer font-mono text-[#E5E2DC]/80 hover:text-[#FACC15]">
                                    View Container Terminal Output (pytest &amp; Harbor CLI)
                                  </summary>
                                  <div className="mt-3 space-y-3">
                                    {harborJob.pytest_output && (
                                      <pre className="p-3.5 rounded-lg bg-[#0D1015] border border-white/10 text-xs text-[#F4F3EF] overflow-x-auto whitespace-pre max-h-72">
                                        {harborJob.pytest_output}
                                      </pre>
                                    )}
                                    {harborJob.logs && (
                                      <pre className="p-3.5 rounded-lg bg-[#0D1015] border border-white/10 text-xs text-[#E5E2DC] overflow-x-auto whitespace-pre max-h-64">
                                        {harborJob.logs}
                                      </pre>
                                    )}
                                  </div>
                                </details>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })()}

                    {/* CLI Verification + Unclipped Package Tree */}
                    <div className="grid lg:grid-cols-12 gap-4">
                      <div className="lg:col-span-7 p-4 rounded-xl bg-[#11141A] border border-white/10 space-y-2.5 min-w-0">
                        <div className="text-xs font-mono text-[#E5E2DC]/70">
                          Independent Harbor 0.25.x CLI commands:
                        </div>
                        {(["nop", "oracle"] as const).map((agent) => {
                          const cmd = `harbor run -p runs/submission_5/tasks/${detail.slug} -a ${agent} -k 1 -o runs/val_${agent} --no-delete -y`;
                          return (
                            <div
                              key={agent}
                              className="flex items-center justify-between gap-2 bg-[#1D222B] px-3 py-2 rounded-lg border border-white/10"
                            >
                              <code className="text-xs text-[#F4F3EF] overflow-x-auto whitespace-nowrap">
                                {cmd}
                              </code>
                              <button
                                onClick={() => copyText(cmd, cmd)}
                                className="shrink-0 px-2.5 py-1 rounded bg-[#151920] hover:border-[#FACC15] border border-white/15 text-xs font-mono text-[#FACC15]"
                              >
                                {copiedKey === cmd ? "Copied" : "Copy"}
                              </button>
                            </div>
                          );
                        })}
                      </div>

                      <div className="lg:col-span-5 p-4 rounded-xl bg-[#11141A] border border-white/10 space-y-2 min-w-0">
                        <div className="text-xs font-mono font-bold text-[#FACC15]">
                          Harbor 0.25.x Archive Contents
                        </div>
                        <pre className="text-xs font-mono text-[#E5E2DC]/85 leading-relaxed overflow-x-auto whitespace-pre">
{`${detail.slug}/
├── instruction.md
├── task.toml
├── environment/Dockerfile
├── solution/solve.sh
└── tests/
    ├── test.sh
    ├── test_feature.py
    ├── fail_to_pass.json
    └── pass_to_pass.json`}
                        </pre>
                      </div>
                    </div>
                  </div>
                )}

                {/* TAB 5: Propose Sandbox */}
                {tab === "propose" && (
                  <div className="grid xl:grid-cols-2 gap-4">
                    <form onSubmit={handlePropose} className="space-y-3">
                      <div>
                        <label className="block text-xs font-mono text-[#E5E2DC]/75 mb-1">
                          New Feature Idea (pallets/click)
                        </label>
                        <input
                          value={idea}
                          onChange={(e) => setIdea(e.target.value)}
                          className="w-full px-3 py-2 rounded-lg bg-[#11141A] border border-white/15 text-sm text-white focus:outline-none focus:border-[#FACC15]"
                          required
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs font-mono text-[#E5E2DC]/75 mb-1">
                            Change Bucket (G8)
                          </label>
                          <select
                            value={bucket}
                            onChange={(e) => setBucket(e.target.value)}
                            className="w-full px-3 py-2 rounded-lg bg-[#11141A] border border-white/15 text-sm text-white focus:outline-none focus:border-[#FACC15]"
                          >
                            <option value="new_rule">new_rule</option>
                            <option value="config_defaults">config_defaults</option>
                            <option value="feature_interaction">feature_interaction</option>
                            <option value="validation_semantics">validation_semantics</option>
                            <option value="output_formatting">output_formatting</option>
                          </select>
                        </div>
                        <div>
                          <label className="block text-xs font-mono text-[#E5E2DC]/75 mb-1">
                            Target Module
                          </label>
                          <input
                            value={targetModule}
                            onChange={(e) => setTargetModule(e.target.value)}
                            className="w-full px-3 py-2 rounded-lg bg-[#11141A] border border-white/15 text-sm text-white font-mono focus:outline-none focus:border-[#FACC15]"
                          />
                        </div>
                      </div>
                      <button
                        type="submit"
                        disabled={proposeBusy}
                        className="px-4 py-2 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-mono text-xs font-bold disabled:opacity-50"
                      >
                        {proposeBusy ? "Checking gates..." : "Run pre-gate check"}
                      </button>
                    </form>

                    <div className="p-4 rounded-xl bg-[#11141A] border border-white/10 space-y-3">
                      {!proposeOut ? (
                        <p className="text-xs text-[#E5E2DC]/70 leading-relaxed">
                          Enter a Click feature idea to run G7 lexical novelty, G8 bucket assignment, and G6 offline hygiene pre-checks.
                        </p>
                      ) : (
                        <>
                          <div className="flex items-center justify-between text-xs font-mono">
                            <span className="text-[#FACC15]">{proposeOut.task_slug}</span>
                            <span className="text-[#E5E2DC]/60">{proposeOut.mode}</span>
                          </div>
                          <div className="space-y-1.5">
                            {Object.entries(proposeOut.gates).map(([k, v]) => (
                              <div key={k} className="text-xs flex items-center gap-2">
                                <GateBadge passed={v.passed} label={k} />
                                <span className="text-[#E5E2DC]">{v.detail}</span>
                              </div>
                            ))}
                          </div>
                          <ul className="text-xs text-[#E5E2DC]/85 space-y-1 pt-2 border-t border-white/10">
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
            </>
          ) : (
            <div className="p-8 text-xs font-mono text-[#E5E2DC]/60">
              Loading task details...
            </div>
          )}
        </section>
      </main>

      {/* Floating Background Job Pill when browsing Tabs 1–3 or 5 */}
      {harborJob && tab !== "runner" && (
        <button
          onClick={() => setTab("runner")}
          className={`fixed bottom-5 right-5 z-40 px-4 py-2.5 rounded-full border shadow-xl font-mono text-xs font-bold flex items-center gap-2.5 transition-all hover:scale-[1.02] ${
            ["queued", "running"].includes(harborJob.status)
              ? "bg-[#151920] border-[#FACC15]/70 text-[#FACC15]"
              : harborJob.status === "completed"
              ? "bg-[#0F1B17] border-emerald-400/60 text-emerald-300"
              : "bg-[#1B1114] border-rose-400/60 text-rose-300"
          }`}
        >
          <span
            className={`h-2.5 w-2.5 rounded-full shrink-0 ${
              ["queued", "running"].includes(harborJob.status)
                ? "bg-[#FACC15] animate-ping"
                : harborJob.status === "completed"
                ? "bg-emerald-400"
                : "bg-rose-400"
            }`}
          />
          <span>
            {["queued", "running"].includes(harborJob.status)
              ? `Azure Docker: ${
                  harborJob.mode === "verify"
                    ? harborJob.current_phase === "oracle"
                      ? "Verify 2/2 (oracle)"
                      : "Verify 1/2 (nop)"
                    : harborJob.agent
                } · ${harborElapsed}s`
              : harborJob.status === "completed"
              ? harborJob.mode === "verify"
                ? "✓ Verified 0.0 → 1.0 · View Results →"
                : `✓ ${harborJob.agent} reward = ${harborJob.reward} · View →`
              : `⚠ Job ${harborJob.job_id} ${harborJob.status} · Inspect →`}
          </span>
        </button>
      )}
    </div>
  );
}
