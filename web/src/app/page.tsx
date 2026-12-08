"use client";

import Link from "next/link";
import { useState } from "react";

const VIDEOS = [
  {
    id: "vYbDPzs2Ujk",
    label: "Live Pipeline & Harbor Demo",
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
    label: "Pitch Deck Walkthrough",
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
    title: "5-Bucket Propose",
    metric: "20 proposed → 4 guard-rejected",
    desc: "Forces 1 distinct feature per change bucket and rejects upstream collisions before authoring.",
  },
  {
    num: "03",
    title: "Harbor Authoring",
    metric: "0 manual task edits",
    desc: "Synthesizes agent-only instruction.md, reference solve.sh patch, tests, and clean Dockerfiles.",
  },
  {
    num: "04",
    title: "Fail-Closed Gates",
    metric: "5 / 5 hard gates pass",
    desc: "Verifies nop (0.0), oracle (1.0), 3× repeat, hygiene, and logs AST mutation + LLM judge scores.",
  },
];

const WINNING_TASKS = [
  {
    slug: "default-map-file-loader",
    bucket: "config_defaults",
    g3: "80%",
    tests: "6 feature tests",
  },
  {
    slug: "table-output-formatter",
    bucket: "output_formatting",
    g3: "73%",
    tests: "6 feature tests",
  },
  {
    slug: "command-alias-resolution",
    bucket: "new_rule",
    g3: "67%",
    tests: "7 feature tests",
  },
  {
    slug: "context-parameter-source-chaining",
    bucket: "feature_interaction",
    g3: "60%",
    tests: "6 feature tests",
  },
  {
    slug: "file-permission-mode-validation",
    bucket: "validation_semantics",
    g3: "33%",
    tests: "6 feature tests",
  },
];

export default function LandingPage() {
  const [activeVideoIdx, setActiveVideoIdx] = useState(0);
  const [heroMode, setHeroMode] = useState<"nop" | "oracle">("nop");
  const activeVideo = VIDEOS[activeVideoIdx];

  return (
    <div className="min-h-screen w-full bg-[#1D222B] text-[#F4F3EF]">
      {/* Full-Width Sticky Header */}
      <header className="sticky top-0 z-30 w-full border-b border-white/10 bg-[#1D222B]/90 backdrop-blur-md">
        <div className="w-full px-6 lg:px-12 xl:px-16 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="h-8 w-8 rounded-md bg-[#FACC15] text-[#1D222B] flex items-center justify-center font-mono text-xs font-bold">
              f2p
            </span>
            <span className="font-display font-bold tracking-tight text-white text-lg">
              fail2pass
            </span>
            <span className="hidden sm:inline-block text-xs font-mono text-[#E5E2DC]/70 border-l border-white/15 pl-3">
              Innodata AI Hackathon · Track 1
            </span>
          </div>

          <nav className="flex items-center gap-6">
            <a
              href="#pipeline"
              className="hidden md:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              Pipeline
            </a>
            <a
              href="#demo-video"
              className="hidden sm:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              Demo Video
            </a>
            <a
              href="#tasks"
              className="hidden md:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              Tasks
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
              className="px-4 py-2 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] text-sm font-bold transition-all"
            >
              Open Workbench →
            </Link>
          </nav>
        </div>
      </header>

      <main className="w-full">
        {/* Band 1: Full-Width Split Hero */}
        <section className="w-full border-b border-white/10">
          <div className="w-full px-6 lg:px-12 xl:px-16 py-14 lg:py-20 grid lg:grid-cols-12 gap-10 lg:gap-12 items-stretch">
            <div className="lg:col-span-7 flex flex-col justify-between space-y-8">
              <div className="space-y-6">
                <div className="inline-flex items-center gap-2 rounded-full border border-[#FACC15]/40 bg-[#FACC15]/10 px-3.5 py-1 text-xs font-mono text-[#FACC15]">
                  <span className="h-1.5 w-1.5 rounded-full bg-[#FACC15]" />
                  <span>Shortlisted Top Performing Team · Harbor 0.25.x</span>
                </div>

                <h1 className="font-display text-4xl sm:text-5xl xl:text-[62px] font-bold tracking-tight text-white leading-[1.04]">
                  Benchmarks shouldn&apos;t be{" "}
                  <span className="text-[#FACC15]">hand-written.</span>
                </h1>

                <p className="text-base sm:text-lg text-[#E5E2DC]/85 leading-relaxed max-w-2xl">
                  <strong className="text-white">fail2pass</strong> reads an
                  unmodified open-source repository (
                  <code className="px-1.5 py-0.5 rounded bg-[#151920] border border-white/15 font-mono text-sm text-[#FACC15]">
                    pallets/click 8.5.1
                  </code>
                  ) and autonomously synthesizes{" "}
                  <strong className="text-white">5 Docker-validated</strong>{" "}
                  new-feature Harbor tasks — specs, reference patches, and tests
                  with zero manual edits.
                </p>

                <div className="flex flex-wrap items-center gap-4 pt-1">
                  <Link
                    href="/workbench"
                    className="px-6 py-3.5 rounded-xl bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-bold text-sm sm:text-base transition-all shadow-lg shadow-black/25"
                  >
                    Launch Live Workbench →
                  </Link>
                  <a
                    href="#demo-video"
                    className="px-6 py-3.5 rounded-xl border border-[#E5E2DC]/30 hover:bg-white/5 text-[#E5E2DC] font-medium text-sm sm:text-base transition-all"
                  >
                    Watch Demo Video ↓
                  </a>
                </div>
              </div>

              <div className="pt-6 grid grid-cols-3 gap-6 border-t border-white/10 max-w-xl">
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

            {/* Right: Putty Grey Interactive Contract Card */}
            <div className="lg:col-span-5 flex">
              <div className="w-full rounded-2xl bg-[#E5E2DC] text-[#1D222B] p-6 shadow-2xl shadow-black/40 border border-white/20 flex flex-col justify-between gap-5">
                <div className="flex items-center justify-between border-b border-[#1D222B]/15 pb-4">
                  <div>
                    <div className="text-[11px] font-mono uppercase tracking-wider text-[#1D222B]/60">
                      Harbor 0.25.0 Verification Contract
                    </div>
                    <div className="font-display font-bold text-lg text-[#1D222B]">
                      default-map-file-loader
                    </div>
                  </div>
                  <div className="flex rounded-lg bg-[#1D222B] p-1 text-xs font-mono">
                    <button
                      onClick={() => setHeroMode("nop")}
                      className={`px-3 py-1.5 rounded transition-colors ${
                        heroMode === "nop"
                          ? "bg-[#FACC15] text-[#1D222B] font-bold"
                          : "text-[#E5E2DC]/80 hover:text-white"
                      }`}
                    >
                      nop (0.0)
                    </button>
                    <button
                      onClick={() => setHeroMode("oracle")}
                      className={`px-3 py-1.5 rounded transition-colors ${
                        heroMode === "oracle"
                          ? "bg-[#FACC15] text-[#1D222B] font-bold"
                          : "text-[#E5E2DC]/80 hover:text-white"
                      }`}
                    >
                      oracle (1.0)
                    </button>
                  </div>
                </div>

                <div className="flex-1 rounded-xl bg-[#151920] text-[#F4F3EF] p-5 font-mono text-xs space-y-3 leading-relaxed flex flex-col justify-between">
                  <div className="space-y-2.5">
                    <div className="text-[#E5E2DC]/60">
                      $ harbor run -p default-map-file-loader -a{" "}
                      <span className="text-[#FACC15] font-semibold">
                        {heroMode}
                      </span>
                    </div>
                    {heroMode === "nop" ? (
                      <>
                        <div>• Base: unmodified pallets/click@cf19179e</div>
                        <div className="text-rose-400">
                          • fail_to_pass: 0/6 passed (missing_attribute_or_option)
                        </div>
                        <div className="text-emerald-400">
                          • pass_to_pass: 2,434/2,434 regressions passed
                        </div>
                      </>
                    ) : (
                      <>
                        <div>• Patch: solution/solve.sh applied cleanly</div>
                        <div className="text-emerald-400">
                          • fail_to_pass: 6/6 new feature tests passed
                        </div>
                        <div className="text-emerald-400">
                          • pass_to_pass: 2,434/2,434 regressions passed
                        </div>
                      </>
                    )}
                  </div>

                  <div className="pt-3 border-t border-white/10 flex items-center justify-between">
                    <span className="text-[#E5E2DC]/60">
                      {heroMode === "nop" ? "G1_nop verdict" : "G2_oracle verdict"}
                    </span>
                    <span className="px-2.5 py-1 rounded bg-[#FACC15] text-[#1D222B] font-bold">
                      {heroMode === "nop" ? "reward = 0.0 · PASS" : "reward = 1.0 · PASS"}
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between text-xs font-mono text-[#1D222B]/75 pt-1">
                  <span>Bucket: config_defaults</span>
                  <span>G3 AST Mutation: 80% (12/15)</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Band 2: Full-Width Putty Grey Pipeline & Storytelling */}
        <section id="pipeline" className="w-full bg-[#E5E2DC] text-[#1D222B] border-b border-[#1D222B]/15">
          <div className="w-full px-6 lg:px-12 xl:px-16 py-16 grid lg:grid-cols-12 gap-10 items-start">
            <div className="lg:col-span-4 space-y-4">
              <p className="text-xs font-mono uppercase tracking-widest text-[#1D222B]/65 font-semibold">
                How The Factory Works
              </p>
              <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight leading-tight">
                Four automated stages. Fail-closed at every gate.
              </h2>
              <p className="text-sm sm:text-base text-[#1D222B]/80 leading-relaxed">
                Any candidate failing a hard gate (baseline, Harbor{" "}
                <code>nop 0.0</code>, <code>oracle 1.0</code>, 3× repeat,
                hygiene, upstream novelty, 5-bucket diversity) is rejected
                automatically. Scored diagnostics (AST mutation, LLM judge,
                solvability) are logged transparently.
              </p>
              <div className="pt-2">
                <Link
                  href="/workbench"
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[#1D222B] hover:bg-[#151920] text-[#FACC15] font-mono text-xs font-bold transition-colors"
                >
                  Inspect Gate Evidence →
                </Link>
              </div>
            </div>

            <div className="lg:col-span-8 grid sm:grid-cols-2 gap-4">
              {STAGES.map((s) => (
                <div
                  key={s.num}
                  className="rounded-2xl bg-[#1D222B] text-[#F4F3EF] p-6 space-y-3 border border-black/10 flex flex-col justify-between"
                >
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="px-2.5 py-1 rounded bg-[#FACC15] text-[#1D222B] font-mono text-xs font-bold">
                        Stage {s.num}
                      </span>
                      <span className="text-xs font-mono text-[#E5E2DC]/65">
                        {s.metric}
                      </span>
                    </div>
                    <h3 className="font-display text-xl font-bold text-white">
                      {s.title}
                    </h3>
                    <p className="text-sm text-[#E5E2DC]/80 leading-relaxed">
                      {s.desc}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Band 3: Full-Width 8/4 Video Theatre */}
        <section id="demo-video" className="w-full border-b border-white/10">
          <div className="w-full px-6 lg:px-12 xl:px-16 py-16 space-y-8">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
              <div className="space-y-1">
                <p className="text-xs font-mono uppercase tracking-widest text-[#FACC15] font-semibold">
                  Video Walkthrough
                </p>
                <h2 className="font-display text-3xl font-bold text-white">
                  See the Task Factory in Action
                </h2>
              </div>
              <div className="flex gap-2">
                <a
                  href={`https://www.youtube.com/watch?v=${activeVideo.id}`}
                  target="_blank"
                  rel="noreferrer"
                  className="px-4 py-2 rounded-lg border border-white/15 bg-[#151920] hover:border-[#FACC15] text-xs font-mono text-[#FACC15] transition-colors"
                >
                  Open on YouTube ↗
                </a>
                <a
                  href="https://www.youtube.com/playlist?list=PLCcdKb-Nc-_8"
                  target="_blank"
                  rel="noreferrer"
                  className="px-4 py-2 rounded-lg border border-white/15 bg-[#151920] hover:border-white/40 text-xs font-mono text-[#E5E2DC] transition-colors"
                >
                  Full Playlist ↗
                </a>
              </div>
            </div>

            <div className="grid lg:grid-cols-12 gap-6 items-stretch">
              <div className="lg:col-span-8 rounded-2xl bg-[#151920] p-3 border border-white/10 shadow-2xl">
                <div className="aspect-video w-full overflow-hidden rounded-xl bg-black">
                  <iframe
                    key={activeVideo.id}
                    className="w-full h-full"
                    src={`https://www.youtube.com/embed/${activeVideo.id}?rel=0`}
                    title={activeVideo.title}
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                    allowFullScreen
                  />
                </div>
              </div>

              <div className="lg:col-span-4 flex flex-col justify-between gap-4">
                <div className="space-y-3">
                  {VIDEOS.map((v, idx) => {
                    const active = activeVideoIdx === idx;
                    return (
                      <button
                        key={v.id}
                        onClick={() => setActiveVideoIdx(idx)}
                        className={`w-full text-left rounded-xl p-4 border transition-all ${
                          active
                            ? "bg-[#E5E2DC] text-[#1D222B] border-[#FACC15] shadow-lg"
                            : "bg-[#151920] text-[#E5E2DC] border-white/10 hover:border-white/30"
                        }`}
                      >
                        <div className="flex items-center justify-between text-xs font-mono mb-1">
                          <span
                            className={`font-bold ${
                              active ? "text-[#1D222B]" : "text-[#FACC15]"
                            }`}
                          >
                            0{idx + 1} · {v.duration}
                          </span>
                          {active && (
                            <span className="px-2 py-0.5 rounded bg-[#1D222B] text-[#FACC15] text-[10px]">
                              NOW PLAYING
                            </span>
                          )}
                        </div>
                        <div className="font-display font-bold text-base">
                          {v.label}
                        </div>
                        <p
                          className={`text-xs mt-1 leading-relaxed ${
                            active ? "text-[#1D222B]/80" : "text-[#E5E2DC]/70"
                          }`}
                        >
                          {v.summary}
                        </p>
                      </button>
                    );
                  })}
                </div>

                <div className="rounded-xl bg-[#151920] border border-white/10 p-4 space-y-2">
                  <div className="text-[11px] font-mono uppercase text-[#FACC15]">
                    Highlights in this video
                  </div>
                  <ul className="space-y-1.5 text-xs font-mono text-[#E5E2DC]/80">
                    {activeVideo.highlights.map((h) => (
                      <li key={h}>{h}</li>
                    ))}
                  </ul>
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

          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {WINNING_TASKS.map((t) => (
              <Link
                key={t.slug}
                href={`/workbench?task=${t.slug}`}
                className="group rounded-2xl bg-[#151920] border border-white/10 hover:border-[#FACC15] p-5 flex flex-col justify-between gap-4 transition-all"
              >
                <div className="space-y-2">
                  <span className="inline-block px-2 py-0.5 rounded bg-white/10 text-[11px] font-mono text-[#E5E2DC]">
                    {t.bucket}
                  </span>
                  <h3 className="font-mono text-sm font-semibold text-white group-hover:text-[#FACC15] transition-colors break-words">
                    {t.slug}
                  </h3>
                </div>

                <div className="pt-3 border-t border-white/10 flex items-center justify-between text-xs font-mono">
                  <span className="text-[#E5E2DC]/70">{t.tests}</span>
                  <span className="text-[#FACC15] font-bold">G3 {t.g3}</span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
