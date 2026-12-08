"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import logo from "@/assets/f2p-icon.png";
import { BenchmarkHeatmapMatrix } from "@/components/VisualCharts";
import { getHealth, HealthStatus, SNAPSHOT_RUN } from "@/lib/api";

const VIDEOS = [
  {
    id: "9a-DYjItfe8",
    shortLabel: "01 · Live Demo",
    label: "Live Prototype Demo",
    duration: "New",
    title: "fail2pass — Coding Task Factory (Live Prototype Demo)",
    summary:
      "Updated product walkthrough and live demonstration of the Coding Task Factory.",
    highlights: [
      "00:00 — Overview & live deployed prototype",
      "01:00 — Harbor 0.25 task inspection & gate verification",
    ],
  },
  {
    id: "vYbDPzs2Ujk",
    shortLabel: "02 · Pipeline (4:12)",
    label: "Pipeline & Harbor Run",
    duration: "4:12",
    title: "fail2pass — Coding Task Factory Live Demo",
    summary:
      "End-to-end execution of factory run, the Rich TUI dashboard, Harbor nop (0.0) & oracle (1.0) Docker validation, and evidence generation.",
    highlights: [
      "00:00 — One-command factory run & AST codebase mapping",
      "01:15 — Live Rich TUI scorecard & gate inspector",
      "02:30 — Docker Harbor nop (0.0) vs oracle (1.0) proof",
    ],
  },
  {
    id: "k1UHbKVKVLA",
    shortLabel: "03 · Pitch Deck (2:14)",
    label: "Pitch Deck",
    duration: "2:14",
    title: "fail2pass — Track 1 Coding Task Factory | Pitch Deck Walkthrough",
    summary:
      "Architecture overview: 5-bucket feature diversity, 7 hard blocking gates vs. 4 scored diagnostic gates, and Linux x86_64 verification.",
    highlights: [
      "00:00 — Problem & fail-closed design principles",
      "00:50 — 7 hard blocking gates vs 4 scored diagnostics",
      "01:40 — Clean Linux x86_64 run results (0 manual edits)",
    ],
  },
] as const;

const STAGES = [
  {
    num: "01",
    title: "Profile & AST Map",
    metric: "2,434 tests · 367 symbols",
    desc: "Confirms the pinned repo passes 3/3 baseline runs, then maps 17 Click modules via Python AST.",
  },
  {
    num: "02",
    title: "5-Bucket Propose & Guards",
    metric: "20 proposed → 4 guard-rejected",
    desc: "Forces 1 distinct feature per change bucket and rejects duplicates or upstream features.",
  },
  {
    num: "03",
    title: "Harbor 0.25 Authoring",
    metric: "0 manual task edits",
    desc: "Synthesizes agent-only instruction.md, reference solve.sh patch, tests, and clean Dockerfiles.",
  },
  {
    num: "04",
    title: "Fail-Closed Gates & Mutation",
    metric: "5 / 5 hard gates pass",
    desc: "Validates nop (0.0), oracle (1.0), 3× repeat, hygiene, and 7-op AST mutation kill scores.",
  },
] as const;

const WINNING_TASKS = [
  {
    slug: "default-map-file-loader",
    bucket: "config_defaults",
    killed: 12,
    total: 15,
    pct: 80,
    tests: "6 feature tests",
    summary: "Load Click Context.default_map values automatically from JSON and INI config files.",
  },
  {
    slug: "table-output-formatter",
    bucket: "output_formatting",
    killed: 11,
    total: 15,
    pct: 73,
    tests: "6 feature tests",
    summary: "Render aligned terminal tables via HelpFormatter with configurable borders and padding.",
  },
  {
    slug: "command-alias-resolution",
    bucket: "new_rule",
    killed: 10,
    total: 15,
    pct: 67,
    tests: "7 feature tests",
    summary: "Register and dispatch Group subcommand aliases with help output integration.",
  },
  {
    slug: "context-parameter-source-chaining",
    bucket: "feature_interaction",
    killed: 9,
    total: 15,
    pct: 60,
    tests: "6 feature tests",
    summary: "Track full parent-to-child ParameterSource inheritance chains across nested contexts.",
  },
  {
    slug: "file-permission-mode-validation",
    bucket: "validation_semantics",
    killed: 5,
    total: 15,
    pct: 33,
    tests: "6 feature tests",
    summary: "Validate and parse Unix octal permission bits with a new FileMode ParamType.",
  },
];

export default function LandingPage() {
  const router = useRouter();
  const [activeVideoIdx, setActiveVideoIdx] = useState(0);
  const [theaterOpen, setTheaterOpen] = useState(false);
  const [activeStage, setActiveStage] = useState(3); // Default to Stage 04 AST Mutant Simulator!
  const [mutantInjected, setMutantInjected] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [cliCopied, setCliCopied] = useState(false);

  const activeVideo = VIDEOS[activeVideoIdx];

  useEffect(() => {
    getHealth().then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    if (!theaterOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setTheaterOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [theaterOpen]);

  return (
    <div className="min-h-screen w-full bg-[#1D222B] text-[#F4F3EF]">
      {/* Full-Width Sticky Header */}
      <header className="sticky top-0 z-30 w-full border-b border-white/10 bg-[#1D222B]/90 backdrop-blur-md">
        <div className="w-full px-6 lg:px-12 xl:px-16 min-h-16 py-2 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Image
              src={logo}
              alt="fail2pass logo"
              width={32}
              height={32}
              priority
              className="h-8 w-8 rounded-md shrink-0"
            />
            <span className="font-display font-bold tracking-tight text-white text-lg">
              fail2pass
            </span>
            <span className="hidden sm:inline-block text-xs font-mono text-[#E5E2DC]/70 border-l border-white/15 pl-3">
              Innodata AI Hackathon · Track 1
            </span>
          </div>

          <nav className="flex items-center gap-5 sm:gap-6">
            <a
              href="#pipeline"
              className="hidden md:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              Interactive Pipeline
            </a>
            <a
              href="#gates"
              className="hidden md:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              Gates
            </a>
            <a
              href="#tasks"
              className="hidden sm:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              5 Tasks
            </a>
            <a
              href="https://github.com/santhoshkumar0918/innodata-coding-task-factory"
              target="_blank"
              rel="noreferrer"
              className="hidden lg:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              GitHub ↗
            </a>
            <Link
              href="/workbench"
              className="px-4 py-2 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] text-sm font-bold transition-all whitespace-nowrap"
            >
              Open Workbench →
            </Link>
          </nav>
        </div>
      </header>

      <main className="w-full">
        {/* Band 1: Full-Width Hero (5/7 Split: Thesis Left, Playable Video Theatre Right) */}
        <section className="w-full border-b border-white/10">
          <div className="w-full px-6 lg:px-12 xl:px-16 py-12 lg:py-16 grid lg:grid-cols-12 gap-8 lg:gap-10 items-center">
            <div className="lg:col-span-5 flex flex-col justify-between space-y-7">
              <div className="space-y-5">
                <div className="inline-flex items-center gap-2 rounded-full border border-[#FACC15]/40 bg-[#FACC15]/10 px-3.5 py-1 text-xs font-mono text-[#FACC15]">
                  <span className="h-1.5 w-1.5 rounded-full bg-[#FACC15]" />
                  <span>Shortlisted Top Team · Harbor 0.25.x</span>
                </div>

                <h1 className="font-display text-4xl sm:text-5xl xl:text-[56px] font-bold tracking-tight text-white leading-[1.04]">
                  Benchmarks shouldn&apos;t be{" "}
                  <span className="text-[#FACC15]">hand-written.</span>
                </h1>

                <p className="text-base text-[#E5E2DC]/85 leading-relaxed">
                  <strong className="text-white">fail2pass</strong> reads an
                  unmodified repository (
                  <code className="px-1.5 py-0.5 rounded bg-[#151920] border border-white/15 font-mono text-sm text-[#FACC15]">
                    pallets/click 8.5.1
                  </code>
                  ) and autonomously produces{" "}
                  <strong className="text-white">5 Docker-validated</strong>{" "}
                  new-feature Harbor tasks — specs, patches, and tests with zero
                  manual edits.
                </p>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <Link
                    href="/workbench?tour=1"
                    className="inline-flex items-center gap-2.5 px-6 py-3.5 rounded-xl bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-bold text-sm sm:text-base transition-all shadow-lg shadow-black/25"
                  >
                    <span className="relative flex h-2.5 w-2.5 shrink-0">
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#1D222B] opacity-55" />
                      <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-[#1D222B]" />
                    </span>
                    <span>▶ Start 30s Judge Tour</span>
                  </Link>
                  <Link
                    href="/workbench"
                    className="px-5 py-3.5 rounded-xl bg-[#E5E2DC] hover:bg-white text-[#1D222B] font-semibold text-sm sm:text-base transition-all"
                  >
                    Launch Workbench →
                  </Link>
                </div>
              </div>

              <div className="pt-5 grid grid-cols-3 gap-4 border-t border-white/10">
                <div>
                  <div className="font-display text-2xl sm:text-3xl font-bold text-[#FACC15]">
                    5 / 5
                  </div>
                  <div className="text-xs text-[#E5E2DC]/70 mt-0.5">
                    Hard Gates Pass
                  </div>
                </div>
                <div>
                  <div className="font-display text-2xl sm:text-3xl font-bold text-white">
                    2,434
                  </div>
                  <div className="text-xs text-[#E5E2DC]/70 mt-0.5">
                    Baseline Tests (3×)
                  </div>
                </div>
                <div>
                  <div className="font-display text-2xl sm:text-3xl font-bold text-white">
                    0 edits
                  </div>
                  <div className="text-xs text-[#E5E2DC]/70 mt-0.5">
                    Manual Task Fixes
                  </div>
                </div>
              </div>
            </div>

            {/* Right 7 cols: Putty Grey Framed YouTube Video Theatre */}
            <div className="lg:col-span-7">
              <div className="rounded-2xl bg-[#E5E2DC] text-[#1D222B] p-3.5 sm:p-4 shadow-2xl shadow-black/40 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap gap-1.5">
                    {VIDEOS.map((v, idx) => (
                      <button
                        key={v.id}
                        onClick={() => setActiveVideoIdx(idx)}
                        className={`whitespace-nowrap px-2.5 py-1.5 rounded-lg text-xs font-mono transition-all ${
                          activeVideoIdx === idx
                            ? "bg-[#1D222B] text-[#FACC15] font-bold shadow-sm"
                            : "bg-[#1D222B]/10 text-[#1D222B]/80 hover:bg-[#1D222B]/20"
                        }`}
                      >
                        {v.shortLabel}
                      </button>
                    ))}
                  </div>

                  <button
                    onClick={() => setTheaterOpen(true)}
                    className="whitespace-nowrap shrink-0 px-3 py-1.5 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] text-xs font-mono font-bold border border-[#1D222B]/15 transition-all"
                    title="Open large theater modal"
                  >
                    ⤢ Theater
                  </button>
                </div>

                <div className="aspect-video w-full overflow-hidden rounded-xl bg-black border border-[#1D222B]/15">
                  <iframe
                    key={activeVideo.id}
                    className={theaterOpen ? "invisible w-full h-full" : "w-full h-full"}
                    src={`https://www.youtube.com/embed/${activeVideo.id}?rel=0`}
                    title={activeVideo.title}
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                    allowFullScreen
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-xs">
                  <span className="font-medium text-[#1D222B]/85 truncate">
                    {activeVideo.title}
                  </span>
                  <div className="flex items-center gap-3 font-mono shrink-0">
                    <a
                      href={`https://www.youtube.com/watch?v=${activeVideo.id}`}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[#1D222B] underline underline-offset-2 hover:opacity-75"
                    >
                      YouTube ↗
                    </a>
                    <a
                      href="https://www.youtube.com/playlist?list=PLCcdKb-Nc-_8"
                      target="_blank"
                      rel="noreferrer"
                      className="text-[#1D222B] underline underline-offset-2 hover:opacity-75"
                    >
                      Playlist ↗
                    </a>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Band 2: Harbor Proof Strip */}
        <section className="w-full bg-[#151920] border-b border-white/10">
          <div className="w-full px-6 lg:px-12 xl:px-16 py-5 grid md:grid-cols-3 gap-4 items-center text-xs font-mono">
            <div className="flex items-center gap-3">
              <span className="whitespace-nowrap shrink-0 px-2.5 py-1 rounded bg-rose-500/15 border border-rose-500/35 text-rose-300 font-bold">
                nop = 0.0
              </span>
              <span className="text-[#E5E2DC]/80">
                Unpatched repo: feature tests fail, 2,434 regressions pass
              </span>
            </div>
            <div className="flex items-center gap-3 md:border-x md:border-white/10 md:px-6">
              <span className="whitespace-nowrap shrink-0 px-2.5 py-1 rounded bg-emerald-500/15 border border-emerald-500/35 text-emerald-300 font-bold">
                oracle = 1.0
              </span>
              <span className="text-[#E5E2DC]/80">
                With solve.sh patch: 100% feature + regression tests pass
              </span>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3 md:pl-2">
              <div className="flex flex-wrap items-center gap-2">
                {health?.live_backend && health?.docker_available ? (
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-emerald-500/15 border border-emerald-400/35 text-emerald-300 font-bold">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                    Azure Docker Live (&lt;25s)
                  </span>
                ) : (
                  <span className="text-[#FACC15]">
                    G3 7-Op AST Mutation: 33%–80% (avg 63%)
                  </span>
                )}
              </div>
              <Link
                href="/workbench"
                className="whitespace-nowrap text-white underline underline-offset-4 hover:text-[#FACC15]"
              >
                Verify live →
              </Link>
            </div>
          </div>
        </section>

        {/* Band 3: Putty Grey Interactive Pipeline & Live Mutant Simulator */}
        <section id="pipeline" className="w-full bg-[#E5E2DC] text-[#1D222B] border-b border-[#1D222B]/15">
          <div className="w-full px-6 lg:px-12 xl:px-16 py-16 space-y-10">
            <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
              <div className="space-y-2 max-w-2xl">
                <p className="text-xs font-mono uppercase tracking-widest text-[#1D222B]/65 font-semibold">
                  Interactive Pipeline Explorer
                </p>
                <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight">
                  Click any stage to inspect real artifacts from <code className="font-mono text-2xl sm:text-3xl">submission_5</code>
                </h2>
              </div>

              {/* Visual Funnel Bar */}
              <div className="w-full lg:w-[440px] space-y-1.5">
                <div className="flex justify-between text-[11px] font-mono text-[#1D222B]/75">
                  <span>20 Proposed</span>
                  <span>16 Bucket-Unique</span>
                  <span className="font-bold text-[#1D222B]">5 Stage-6 Tasks</span>
                </div>
                <div className="h-3 w-full rounded-full bg-[#1D222B]/15 overflow-hidden flex">
                  <div className="h-full bg-[#1D222B] w-[25%]" title="5 Stage-6 Validated" />
                  <div className="h-full bg-[#1D222B]/55 w-[55%]" title="11 Other Validated/Authored" />
                  <div className="h-full bg-rose-500/75 w-[20%]" title="4 G8_variation Guard-Rejected" />
                </div>
              </div>
            </div>

            <div className="grid lg:grid-cols-12 gap-6 items-stretch">
              {/* Left 5 cols: Clickable Stage Stepper */}
              <div className="lg:col-span-5 flex flex-col gap-3">
                {STAGES.map((s, idx) => {
                  const selected = activeStage === idx;
                  return (
                    <button
                      key={s.num}
                      onClick={() => setActiveStage(idx)}
                      className={`w-full text-left rounded-2xl p-4 sm:p-5 border transition-all flex items-start justify-between gap-4 ${
                        selected
                          ? "bg-[#1D222B] text-[#F4F3EF] border-[#1D222B] shadow-xl"
                          : "bg-[#D6D2CA]/70 text-[#1D222B] border-[#1D222B]/15 hover:bg-[#D6D2CA]"
                      }`}
                    >
                      <div className="space-y-1.5">
                        <div className="flex items-center gap-2.5">
                          <span
                            className={`px-2 py-0.5 rounded font-mono text-xs font-bold ${
                              selected
                                ? "bg-[#FACC15] text-[#1D222B]"
                                : "bg-[#1D222B] text-[#FACC15]"
                            }`}
                          >
                            {s.num}
                          </span>
                          <span className="font-display font-bold text-base sm:text-lg">
                            {s.title}
                          </span>
                        </div>
                        <p
                          className={`text-xs sm:text-sm leading-relaxed ${
                            selected ? "text-[#E5E2DC]/80" : "text-[#1D222B]/75"
                          }`}
                        >
                          {s.desc}
                        </p>
                      </div>
                      <span
                        className={`shrink-0 text-[11px] font-mono ${
                          selected ? "text-[#FACC15]" : "text-[#1D222B]/60"
                        }`}
                      >
                        {selected ? "ACTIVE →" : s.metric}
                      </span>
                    </button>
                  );
                })}
              </div>

              {/* Right 7 cols: Live Stage Artifact Card */}
              <div className="lg:col-span-7 rounded-2xl bg-[#1D222B] text-[#F4F3EF] p-6 shadow-2xl flex flex-col justify-between gap-5">
                {activeStage === 0 && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between border-b border-white/10 pb-3">
                      <span className="font-mono text-xs text-[#FACC15] font-bold">
                        STAGE 01 OUTPUT · AST CODEBASE MAP & BASELINE (G0)
                      </span>
                      <span className="font-mono text-xs text-emerald-300">
                        2,434 / 2,434 PASS (3×)
                      </span>
                    </div>
                    <p className="text-sm text-[#E5E2DC]/85">
                      Before any LLM runs, the factory checks out unmodified commit{" "}
                      <code className="text-[#FACC15]">cf19179e</code>, runs the full Click
                      test suite 3 consecutive times (0 flakes), and builds an AST symbol graph:
                    </p>
                    <div className="grid sm:grid-cols-3 gap-3 font-mono text-xs">
                      <div className="p-3.5 rounded-xl bg-[#151920] border border-white/10">
                        <div className="text-[#FACC15] text-xl font-bold">17</div>
                        <div className="text-[#E5E2DC]/75 mt-1">Click Modules Indexed</div>
                      </div>
                      <div className="p-3.5 rounded-xl bg-[#151920] border border-white/10">
                        <div className="text-white text-xl font-bold">367</div>
                        <div className="text-[#E5E2DC]/75 mt-1">Public Classes & Methods</div>
                      </div>
                      <div className="p-3.5 rounded-xl bg-[#151920] border border-white/10">
                        <div className="text-emerald-300 text-xl font-bold">444 KB</div>
                        <div className="text-[#E5E2DC]/75 mt-1">Upstream Novelty Corpus</div>
                      </div>
                    </div>
                  </div>
                )}

                {activeStage === 1 && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between border-b border-white/10 pb-3">
                      <span className="font-mono text-xs text-[#FACC15] font-bold">
                        STAGE 02 OUTPUT · GUARD REJECTIONS (G7 & G8_variation)
                      </span>
                      <span className="font-mono text-xs text-rose-300">
                        4 Candidates Blocked
                      </span>
                    </div>
                    <p className="text-sm text-[#E5E2DC]/85">
                      Out of 20 proposed features, duplicate buckets and near-duplicate specs are
                      rejected fail-closed so the final 5 tasks stay behaviorally distinct:
                    </p>
                    <div className="grid sm:grid-cols-2 gap-3 text-xs font-mono">
                      {[
                        ["exclusive-option-groups", "new_rule", "bucket 'new_rule' already covered"],
                        ["progressbar-termui-integration", "feature_interaction", "bucket 'feature_interaction' already covered"],
                        ["json-error-formatting", "output_formatting", "bucket 'output_formatting' already covered"],
                        ["semantic-version-validation", "validation_semantics", "bucket 'validation_semantics' already covered"],
                      ].map(([slug, bkt, reason]) => (
                        <div
                          key={slug}
                          className="p-3 rounded-xl bg-[#151920] border border-rose-500/30 space-y-1"
                        >
                          <div className="text-rose-300 font-bold">✕ {slug}</div>
                          <div className="text-[#E5E2DC]/60">{bkt}</div>
                          <div className="text-[#E5E2DC]/85">{reason}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeStage === 2 && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between border-b border-white/10 pb-3">
                      <span className="font-mono text-xs text-[#FACC15] font-bold">
                        STAGE 03 OUTPUT · HARBOR 0.25.X PACKAGE LAYOUT
                      </span>
                      <span className="font-mono text-xs text-emerald-300">
                        G6 Hygiene Clean
                      </span>
                    </div>
                    <p className="text-sm text-[#E5E2DC]/85">
                      Every task emits the exact 5-part Harbor bundle. Agents only ever see{" "}
                      <code className="text-[#FACC15]">instruction.md</code>; Docker builds exclude{" "}
                      <code>tests/</code> and <code>solution/</code>:
                    </p>
                    <pre className="p-4 rounded-xl bg-[#151920] border border-white/10 text-xs font-mono text-[#E5E2DC] leading-relaxed overflow-x-auto">
{`<task-slug>/
├── instruction.md          # Agent-only specification (R1..Rn, no test/patch leaks)
├── task.toml               # schema_version, base_commit = cf19179e...
├── environment/Dockerfile  # Pinned Python 3.12 + unmodified click@8.5.1
├── solution/solve.sh       # Reference patch applied via git apply
└── tests/
    ├── test.sh             # Writes deterministic /logs/verifier/reward.txt
    ├── fail_to_pass.json   # 6–7 new-feature tests
    └── pass_to_pass.json   # 2,434 Click regression tests`}
                    </pre>
                  </div>
                )}

                {activeStage === 3 && (
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
                      <span className="font-mono text-xs text-[#FACC15] font-bold">
                        STAGE 04 INTERACTIVE PROOF · G3 AST MUTATION SIMULATOR
                      </span>
                      <div className="flex rounded-lg bg-[#151920] p-1 border border-white/10 text-xs font-mono">
                        <button
                          onClick={() => setMutantInjected(false)}
                          className={`px-2.5 py-1 rounded transition-colors ${
                            !mutantInjected
                              ? "bg-emerald-500/20 text-emerald-300 font-bold"
                              : "text-[#E5E2DC]/70 hover:text-white"
                          }`}
                        >
                          Clean Oracle Patch
                        </button>
                        <button
                          onClick={() => setMutantInjected(true)}
                          className={`px-2.5 py-1 rounded transition-colors ${
                            mutantInjected
                              ? "bg-rose-500/20 text-rose-300 font-bold"
                              : "text-[#E5E2DC]/70 hover:text-white"
                          }`}
                        >
                          Inject AST Mutant (bool_negate)
                        </button>
                      </div>
                    </div>

                    <p className="text-sm text-[#E5E2DC]/85">
                      Toggle an AST mutation from <code className="text-[#FACC15]">default-map-file-loader</code>{" "}
                      (<code className="text-[#FACC15]">src/click/core.py:945</code>) to see how{" "}
                      <code>G3</code> proves our feature tests catch broken implementations:
                    </p>

                    <div className="rounded-xl bg-[#151920] border border-white/10 p-4 font-mono text-xs space-y-1.5 overflow-x-auto">
                      <div className="text-[#E5E2DC]/55"># src/click/core.py — Context.load_default_map_from_file</div>
                      <div className="text-[#E5E2DC]">943 |  path = pathlib.Path(filepath)</div>
                      <div className="text-[#E5E2DC]">944 |  if not path.exists():</div>
                      {!mutantInjected ? (
                        <div className="bg-emerald-500/15 text-emerald-300 px-2 py-0.5 rounded">
                          945 |      if required: raise FileNotFoundError(path)
                        </div>
                      ) : (
                        <div className="bg-rose-500/20 text-rose-300 px-2 py-0.5 rounded">
                          945 | -    if required:   →   + if not required:   # [AST MUTANT: bool_negate]
                        </div>
                      )}
                      <div className="text-[#E5E2DC]">946 |      return</div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-white/10 text-xs font-mono">
                      {!mutantInjected ? (
                        <>
                          <span className="text-emerald-300">
                            ✓ test_load_default_map_missing PASSED · 6/6 fail_to_pass
                          </span>
                          <span className="px-2.5 py-1 rounded bg-emerald-500/15 text-emerald-300 font-bold">
                            reward = 1.0
                          </span>
                        </>
                      ) : (
                        <>
                          <span className="text-rose-300">
                            ✕ test_load_default_map_missing FAILED — Mutant KILLED!
                          </span>
                          <span className="px-2.5 py-1 rounded bg-[#FACC15] text-[#1D222B] font-bold">
                            G3 Killed 12/15 (80%)
                          </span>
                        </>
                      )}
                    </div>
                  </div>
                )}

                {/* Gate Tiers Legend Footer inside Stage Card */}
                <div id="gates" className="grid sm:grid-cols-2 gap-3 pt-4 border-t border-white/10 text-xs">
                  <div className="p-3 rounded-xl bg-[#151920] border border-emerald-400/25">
                    <div className="font-mono font-bold text-emerald-300">
                      7 Hard Blocking Gates (5/5 Pass)
                    </div>
                    <div className="text-[#E5E2DC]/75 mt-1">
                      G0 Baseline · G1 nop (0.0) · G2 oracle (1.0) · G5 3× · G6 Hygiene · G7 Novelty · G8 Diversity
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-[#151920] border border-[#FACC15]/25">
                    <div className="font-mono font-bold text-[#FACC15]">
                      4 Scored Diagnostic Gates
                    </div>
                    <div className="text-[#E5E2DC]/75 mt-1">
                      G3 7-Op AST Mutation · G4 LLM Spec Judge · G8b Solvability · G8c Alt-Solution
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Band 4: Full-Width 5-Task Showcase */}
        <section id="tasks" className="w-full px-6 lg:px-12 xl:px-16 py-16 space-y-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div className="space-y-1">
              <p className="text-xs font-mono uppercase tracking-widest text-[#FACC15] font-semibold">
                Verified Output · runs/submission_5
              </p>
              <h2 className="font-display text-3xl font-bold text-white">
                5 Generated Harbor Packages
              </h2>
            </div>
            <Link
              href="/workbench"
              className="px-5 py-2.5 rounded-xl bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-bold text-sm transition-all w-fit"
            >
              Open Full Workbench →
            </Link>
          </div>

          <BenchmarkHeatmapMatrix
            tasks={SNAPSHOT_RUN.tasks}
            selectedSlug=""
            onSelect={(slug) => router.push(`/workbench?task=${slug}`)}
          />

          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {WINNING_TASKS.map((t) => (
              <Link
                key={t.slug}
                href={`/workbench?task=${t.slug}`}
                className="group rounded-2xl bg-[#151920] border border-white/10 hover:border-[#FACC15] hover:-translate-y-0.5 p-5 flex flex-col justify-between gap-4 transition-all"
              >
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-block px-2 py-0.5 rounded bg-white/10 text-[11px] font-mono text-[#E5E2DC]">
                      {t.bucket}
                    </span>
                    <span className="text-[11px] font-mono text-emerald-300">
                      0.0 → 1.0
                    </span>
                  </div>
                  <h3 className="font-mono text-sm font-semibold text-white group-hover:text-[#FACC15] transition-colors break-words">
                    {t.slug}
                  </h3>
                  <p className="text-xs text-[#E5E2DC]/75 leading-relaxed">
                    {t.summary}
                  </p>
                </div>

                <div className="space-y-2.5 pt-3 border-t border-white/10">
                  <div className="flex items-center justify-between text-[11px] font-mono">
                    <span className="text-[#E5E2DC]/65">G3 AST Mut</span>
                    <span className="text-[#FACC15] font-bold">
                      {t.pct}% ({t.killed}/{t.total})
                    </span>
                  </div>
                  <div className="flex gap-0.5">
                    {Array.from({ length: t.total }).map((_, i) => (
                      <span
                        key={i}
                        className={`h-2 flex-1 rounded-[1px] ${
                          i < t.killed
                            ? t.pct >= 70
                              ? "bg-emerald-400"
                              : "bg-[#FACC15]"
                            : "bg-white/15"
                        }`}
                      />
                    ))}
                  </div>
                  <div className="flex items-center justify-between text-xs font-mono text-[#E5E2DC]/70 group-hover:text-white pt-1">
                    <span>{t.tests}</span>
                    <span className="text-[#FACC15]">Inspect Diff →</span>
                  </div>
                </div>
              </Link>
            ))}
          </div>

          <div className="rounded-xl bg-[#151920] border border-white/10 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs font-mono">
            <div className="min-w-0 space-y-1">
              <div className="text-[#FACC15] font-bold">
                REPRODUCE INDEPENDENTLY · HARBOR 0.25.X CLI (LINUX X86_64)
              </div>
              <code className="block text-[#E5E2DC] overflow-x-auto whitespace-nowrap">
                harbor run -p runs/submission_5/tasks/default-map-file-loader -a oracle -k 1 -o runs/val_oracle --no-delete -y
              </code>
            </div>
            <button
              onClick={() => {
                navigator.clipboard
                  ?.writeText(
                    "harbor run -p runs/submission_5/tasks/default-map-file-loader -a oracle -k 1 -o runs/val_oracle --no-delete -y"
                  )
                  .catch(() => {});
                setCliCopied(true);
                setTimeout(() => setCliCopied(false), 1800);
              }}
              className="shrink-0 px-3.5 py-2 rounded-lg bg-[#1D222B] hover:border-[#FACC15] border border-white/20 text-[#FACC15] font-bold"
            >
              {cliCopied ? "✓ Copied CLI" : "Copy CLI Command"}
            </button>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="w-full border-t border-white/10 bg-[#151920]">
        <div className="w-full px-6 lg:px-12 xl:px-16 py-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-xs font-mono text-[#E5E2DC]/70">
          <div>
            <span className="text-white font-bold">Team fail2pass</span> · Innodata AI Hackathon 2026 · Track 1 Coding Task Factory
          </div>
          <div className="flex flex-wrap gap-5">
            <Link href="/workbench" className="hover:text-[#FACC15] transition-colors">
              Live Workbench
            </Link>
            <a
              href="https://www.youtube.com/playlist?list=PLCcdKb-Nc-_8"
              target="_blank"
              rel="noreferrer"
              className="hover:text-[#FACC15] transition-colors"
            >
              YouTube Playlist ↗
            </a>
            <a
              href="https://github.com/santhoshkumar0918/innodata-coding-task-factory"
              target="_blank"
              rel="noreferrer"
              className="hover:text-[#FACC15] transition-colors"
            >
              GitHub Repository ↗
            </a>
          </div>
        </div>
      </footer>

      {/* Pop-out Theater Modal Card */}
      {theaterOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Demo Video Theater"
          className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4 sm:p-8"
          onClick={() => setTheaterOpen(false)}
        >
          <div
            className="w-full max-w-6xl rounded-2xl bg-[#E5E2DC] text-[#1D222B] p-4 sm:p-5 shadow-2xl space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap gap-2">
                {VIDEOS.map((v, idx) => (
                  <button
                    key={v.id}
                    onClick={() => setActiveVideoIdx(idx)}
                    className={`px-3.5 py-1.5 rounded-lg text-xs font-mono transition-all ${
                      activeVideoIdx === idx
                        ? "bg-[#1D222B] text-[#FACC15] font-bold"
                        : "bg-[#1D222B]/10 text-[#1D222B] hover:bg-[#1D222B]/20"
                    }`}
                  >
                    {v.shortLabel}
                  </button>
                ))}
              </div>
              <button
                onClick={() => setTheaterOpen(false)}
                className="px-3.5 py-1.5 rounded-lg bg-[#1D222B] text-[#FACC15] font-mono text-xs font-bold hover:opacity-90"
              >
                ✕ Close (Esc)
              </button>
            </div>

            <div className="aspect-video w-full overflow-hidden rounded-xl bg-black">
              <iframe
                key={`modal-${activeVideo.id}`}
                className="w-full h-full"
                src={`https://www.youtube.com/embed/${activeVideo.id}?rel=0&autoplay=1`}
                title={activeVideo.title}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                allowFullScreen
              />
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
              <div className="space-y-1">
                <div className="font-display font-bold text-sm text-[#1D222B]">
                  {activeVideo.title}
                </div>
                <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-[#1D222B]/75">
                  {activeVideo.highlights.map((h) => (
                    <span key={h}>{h}</span>
                  ))}
                </div>
              </div>
              <a
                href={`https://www.youtube.com/watch?v=${activeVideo.id}`}
                target="_blank"
                rel="noreferrer"
                className="shrink-0 px-4 py-2 rounded-lg bg-[#1D222B] text-[#FACC15] font-mono font-bold"
              >
                Watch on YouTube ↗
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
