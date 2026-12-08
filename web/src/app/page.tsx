"use client";

import Link from "next/link";
import { useState } from "react";

const VIDEOS = [
  {
    id: "vYbDPzs2Ujk",
    label: "01 · Live Pipeline & Harbor Demo",
    duration: "4:12",
    title: "fail2pass — Coding Task Factory Live Demo",
    summary:
      "End-to-end run of factory run, the Rich TUI dashboard, Harbor nop (0.0) & oracle (1.0) Docker validation, and evidence generation.",
  },
  {
    id: "k1UHbKVKVLA",
    label: "02 · Pitch Deck Walkthrough",
    duration: "2:14",
    title: "fail2pass — Track 1 Coding Task Factory | Pitch Deck Walkthrough",
    summary:
      "Architecture overview: 5-bucket feature diversity, 7 hard blocking gates vs. 4 scored diagnostic gates, and Linux x86_64 results.",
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
    metric: "20 → 4 guard-rejected",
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
  { slug: "default-map-file-loader", bucket: "config_defaults", g3: "80%" },
  { slug: "table-output-formatter", bucket: "output_formatting", g3: "73%" },
  { slug: "command-alias-resolution", bucket: "new_rule", g3: "67%" },
  { slug: "context-parameter-source-chaining", bucket: "feature_interaction", g3: "60%" },
  { slug: "file-permission-mode-validation", bucket: "validation_semantics", g3: "33%" },
];

export default function LandingPage() {
  const [activeVideoIdx, setActiveVideoIdx] = useState(0);
  const [heroMode, setHeroMode] = useState<"nop" | "oracle">("nop");
  const activeVideo = VIDEOS[activeVideoIdx];

  return (
    <div className="min-h-screen bg-[#1D222B] text-[#F4F3EF]">
      {/* Sticky Header */}
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#1D222B]/90 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="h-8 w-8 rounded-md bg-[#FACC15] text-[#1D222B] flex items-center justify-center font-mono text-xs font-bold">
              f2p
            </span>
            <span className="font-display font-bold tracking-tight text-white text-lg">
              fail2pass
            </span>
            <span className="hidden sm:inline-block text-xs font-mono text-[#E5E2DC]/70 border-l border-white/15 pl-3">
              Innodata Hackathon · Track 1
            </span>
          </div>

          <nav className="flex items-center gap-6">
            <a
              href="#story"
              className="hidden md:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              Why It Matters
            </a>
            <a
              href="#demo-video"
              className="hidden sm:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              Demo Video
            </a>
            <a
              href="#pipeline"
              className="hidden md:inline-block text-sm text-[#E5E2DC]/80 hover:text-[#FACC15] transition-colors"
            >
              Pipeline
            </a>
            <Link
              href="/workbench"
              className="px-4 py-2 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] text-sm font-semibold transition-all shadow-sm"
            >
              Open Workbench →
            </Link>
          </nav>
        </div>
      </header>

      <main>
        {/* Chapter 1: Hero (60% Ink Heather stage, 30% Putty Grey proof card, 10% Canary Flash CTA) */}
        <section className="max-w-6xl mx-auto px-6 pt-14 pb-16 sm:pt-20 sm:pb-24 grid lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#FACC15]/40 bg-[#FACC15]/10 px-3.5 py-1 text-xs font-mono text-[#FACC15]">
              <span className="h-1.5 w-1.5 rounded-full bg-[#FACC15]" />
              <span>Shortlisted Top Performing Team · Harbor 0.25.x</span>
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-[56px] font-bold tracking-tight text-white leading-[1.06]">
              Benchmarks shouldn&apos;t be{" "}
              <span className="text-[#FACC15]">hand-written.</span>
            </h1>

            <p className="text-base sm:text-lg text-[#E5E2DC]/85 leading-relaxed max-w-xl">
              <strong className="text-white">fail2pass</strong> reads an
              unmodified repository (
              <code className="px-1.5 py-0.5 rounded bg-[#151920] border border-white/15 font-mono text-sm text-[#FACC15]">
                pallets/click 8.5.1
              </code>
              ) and autonomously produces{" "}
              <strong className="text-white">5 Docker-validated</strong>{" "}
              new-feature Harbor tasks — with zero manual task edits.
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <Link
                href="/workbench"
                className="px-6 py-3.5 rounded-xl bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-bold text-sm sm:text-base transition-all shadow-lg shadow-black/25"
              >
                Launch Live Workbench →
              </Link>
              <a
                href="#demo-video"
                className="px-6 py-3.5 rounded-xl border border-[#E5E2DC]/30 bg-transparent hover:bg-white/5 text-[#E5E2DC] font-medium text-sm sm:text-base transition-all"
              >
                Watch Demo Video ↓
              </a>
            </div>

            <div className="pt-6 grid grid-cols-3 gap-6 border-t border-white/10 max-w-lg">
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

          {/* Putty Grey Interactive Contract Card */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl bg-[#E5E2DC] text-[#1D222B] p-5 sm:p-6 shadow-2xl shadow-black/40 border border-white/20 space-y-4">
              <div className="flex items-center justify-between border-b border-[#1D222B]/15 pb-3">
                <div>
                  <div className="text-[11px] font-mono uppercase tracking-wider text-[#1D222B]/60">
                    Harbor 0.25.0 Contract
                  </div>
                  <div className="font-display font-bold text-base text-[#1D222B]">
                    default-map-file-loader
                  </div>
                </div>
                <div className="flex rounded-lg bg-[#1D222B] p-1 text-[11px] font-mono">
                  <button
                    onClick={() => setHeroMode("nop")}
                    className={`px-2.5 py-1 rounded transition-colors ${
                      heroMode === "nop"
                        ? "bg-[#FACC15] text-[#1D222B] font-bold"
                        : "text-[#E5E2DC]/80 hover:text-white"
                    }`}
                  >
                    nop (0.0)
                  </button>
                  <button
                    onClick={() => setHeroMode("oracle")}
                    className={`px-2.5 py-1 rounded transition-colors ${
                      heroMode === "oracle"
                        ? "bg-[#FACC15] text-[#1D222B] font-bold"
                        : "text-[#E5E2DC]/80 hover:text-white"
                    }`}
                  >
                    oracle (1.0)
                  </button>
                </div>
              </div>

              <div className="rounded-xl bg-[#151920] text-[#F4F3EF] p-4 font-mono text-xs space-y-2.5 leading-relaxed">
                <div className="text-[#E5E2DC]/60">
                  $ harbor run -p default-map-file-loader -a{" "}
                  <span className="text-[#FACC15] font-semibold">{heroMode}</span>
                </div>
                {heroMode === "nop" ? (
                  <>
                    <div>• Target: unmodified pallets/click@cf19179e</div>
                    <div className="text-rose-400">
                      • fail_to_pass: 0/6 passed (missing_attribute_or_option)
                    </div>
                    <div className="text-emerald-400">
                      • pass_to_pass: 2,434/2,434 regressions passed
                    </div>
                    <div className="pt-2 border-t border-white/10 flex items-center justify-between">
                      <span className="text-[#E5E2DC]/60">G1_nop gate</span>
                      <span className="px-2 py-0.5 rounded bg-[#FACC15] text-[#1D222B] font-bold">
                        reward = 0.0 · PASS
                      </span>
                    </div>
                  </>
                ) : (
                  <>
                    <div>• Target: solution/solve.sh applied cleanly</div>
                    <div className="text-emerald-400">
                      • fail_to_pass: 6/6 new feature tests passed
                    </div>
                    <div className="text-emerald-400">
                      • pass_to_pass: 2,434/2,434 regressions passed
                    </div>
                    <div className="pt-2 border-t border-white/10 flex items-center justify-between">
                      <span className="text-[#E5E2DC]/60">G2_oracle gate</span>
                      <span className="px-2 py-0.5 rounded bg-[#FACC15] text-[#1D222B] font-bold">
                        reward = 1.0 · PASS
                      </span>
                    </div>
                  </>
                )}
              </div>

              <div className="flex items-center justify-between text-xs font-mono text-[#1D222B]/75">
                <span>Bucket: config_defaults</span>
                <span>G3 AST Mutation: 80% (12/15)</span>
              </div>
            </div>
          </div>
        </section>

        {/* Chapter 2: Storytelling — Problem vs Factory (Putty Grey Band = 30% Surface) */}
        <section id="story" className="bg-[#E5E2DC] text-[#1D222B] py-16">
          <div className="max-w-6xl mx-auto px-6 space-y-10">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-mono uppercase tracking-widest text-[#1D222B]/65 font-semibold">
                The Storytelling
              </p>
              <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight">
                Why existing coding benchmarks fail — and how fail2pass fixes it.
              </h2>
            </div>

            <div className="grid md:grid-cols-2 gap-6">
              <div className="rounded-2xl bg-[#D6D2CA]/70 border border-[#1D222B]/15 p-6 sm:p-8 space-y-4">
                <div className="inline-block px-2.5 py-1 rounded bg-[#1D222B]/10 font-mono text-xs font-semibold text-[#1D222B]">
                  Before · Manual Benchmarks
                </div>
                <h3 className="font-display text-xl font-bold">
                  Slow, Leaky & Bug-Fix Heavy
                </h3>
                <ul className="space-y-2.5 text-sm text-[#1D222B]/80 leading-relaxed">
                  <li>• Hand-authored specs leak solution details or git history.</li>
                  <li>• Most tasks test small bug fixes rather than greenfield features.</li>
                  <li>• Weak test suites pass broken implementations without mutation checks.</li>
                  <li>• Single-run checks miss flaky tests and environment drift.</li>
                </ul>
              </div>

              <div className="rounded-2xl bg-[#1D222B] text-[#F4F3EF] p-6 sm:p-8 space-y-4 shadow-xl">
                <div className="inline-block px-2.5 py-1 rounded bg-[#FACC15] font-mono text-xs font-bold text-[#1D222B]">
                  After · fail2pass Factory
                </div>
                <h3 className="font-display text-xl font-bold text-white">
                  Spec-First, Fail-Closed & Docker-Proven
                </h3>
                <ul className="space-y-2.5 text-sm text-[#E5E2DC]/85 leading-relaxed">
                  <li>
                    • <strong className="text-white">New features only</strong>{" "}
                    from unmodified <code className="text-[#FACC15]">cf19179e</code>,
                    checked behaviorally against <code className="text-[#FACC15]">origin/main</code>.
                  </li>
                  <li>
                    • <strong className="text-white">7 hard blocking gates</strong>{" "}
                    reject any failing or unrunnable task automatically.
                  </li>
                  <li>
                    • <strong className="text-white">4 scored diagnostics</strong>{" "}
                    (7-op AST mutation, LLM judge, solvability, alt-solution) logged in evidence.
                  </li>
                  <li>
                    • <strong className="text-white">1-command offline replay</strong>{" "}
                    via <code className="text-[#FACC15]">llm_cache/</code> with zero API keys.
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </section>

        {/* Chapter 3: Video Theatre */}
        <section id="demo-video" className="max-w-6xl mx-auto px-6 py-16 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div className="space-y-1">
              <p className="text-xs font-mono uppercase tracking-widest text-[#FACC15] font-semibold">
                Watch It Work
              </p>
              <h2 className="font-display text-3xl font-bold text-white">
                Demo Video & Pitch Walkthrough
              </h2>
            </div>

            <div className="inline-flex rounded-xl bg-[#151920] p-1 border border-white/10">
              {VIDEOS.map((v, idx) => (
                <button
                  key={v.id}
                  onClick={() => setActiveVideoIdx(idx)}
                  className={`px-3.5 py-2 rounded-lg text-xs font-mono transition-all ${
                    activeVideoIdx === idx
                      ? "bg-[#FACC15] text-[#1D222B] font-bold"
                      : "text-[#E5E2DC]/75 hover:text-white"
                  }`}
                >
                  {v.label} ({v.duration})
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-2xl bg-[#151920] p-3 sm:p-5 border border-white/10 shadow-2xl space-y-4">
            <div className="aspect-video w-full overflow-hidden rounded-xl bg-black border border-white/10">
              <iframe
                key={activeVideo.id}
                className="w-full h-full"
                src={`https://www.youtube.com/embed/${activeVideo.id}?rel=0`}
                title={activeVideo.title}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                allowFullScreen
              />
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-1">
              <div className="space-y-1">
                <h3 className="text-base font-semibold text-white">
                  {activeVideo.title}
                </h3>
                <p className="text-sm text-[#E5E2DC]/75">{activeVideo.summary}</p>
              </div>
              <div className="flex shrink-0 gap-2">
                <a
                  href={`https://www.youtube.com/watch?v=${activeVideo.id}`}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3.5 py-2 rounded-lg border border-white/15 bg-[#1D222B] hover:border-[#FACC15] text-xs font-mono text-[#FACC15] transition-colors"
                >
                  Open on YouTube ↗
                </a>
                <a
                  href="https://www.youtube.com/playlist?list=PLCcdKb-Nc-_8"
                  target="_blank"
                  rel="noreferrer"
                  className="px-3.5 py-2 rounded-lg border border-white/15 bg-[#1D222B] hover:border-white/40 text-xs font-mono text-[#E5E2DC] transition-colors"
                >
                  Playlist ↗
                </a>
              </div>
            </div>
          </div>
        </section>

        {/* Chapter 4: 4-Stage Assembly Line */}
        <section id="pipeline" className="max-w-6xl mx-auto px-6 py-10 space-y-8">
          <div className="space-y-1">
            <p className="text-xs font-mono uppercase tracking-widest text-[#FACC15] font-semibold">
              How It Runs
            </p>
            <h2 className="font-display text-3xl font-bold text-white">
              Four-Stage Automated Assembly Line
            </h2>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {STAGES.map((s) => (
              <div
                key={s.num}
                className="rounded-2xl bg-[#E5E2DC] text-[#1D222B] p-6 space-y-3 border border-white/20"
              >
                <div className="flex items-center justify-between">
                  <span className="px-2.5 py-1 rounded bg-[#1D222B] text-[#FACC15] font-mono text-xs font-bold">
                    Stage {s.num}
                  </span>
                </div>
                <h3 className="font-display text-lg font-bold">{s.title}</h3>
                <div className="text-xs font-mono font-semibold text-[#1D222B]/70">
                  {s.metric}
                </div>
                <p className="text-sm text-[#1D222B]/80 leading-relaxed">
                  {s.desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Chapter 5: Output Preview & Final CTA */}
        <section className="max-w-6xl mx-auto px-6 py-12 pb-20">
          <div className="rounded-2xl bg-[#151920] border border-white/10 p-8 sm:p-10 grid lg:grid-cols-12 gap-8 items-center">
            <div className="lg:col-span-7 space-y-3">
              <div className="text-xs font-mono uppercase tracking-widest text-[#FACC15]">
                Verified Output · runs/submission_5
              </div>
              <h2 className="font-display text-2xl sm:text-3xl font-bold text-white">
                Inspect all 5 Harbor packages in the live workbench
              </h2>
              <p className="text-sm sm:text-base text-[#E5E2DC]/80 leading-relaxed">
                Explore every <code className="text-[#FACC15]">instruction.md</code>,
                reference patch diff, 7-op AST mutation kill meter, live{" "}
                <code className="text-[#FACC15]">G6</code> hygiene runner, and
                downloadable Harbor <code className="text-[#FACC15]">.zip</code>{" "}
                archives.
              </p>
              <div className="pt-2">
                <Link
                  href="/workbench"
                  className="inline-block px-6 py-3.5 rounded-xl bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-bold text-sm sm:text-base transition-all"
                >
                  Open Live Workbench →
                </Link>
              </div>
            </div>

            <div className="lg:col-span-5 rounded-xl bg-[#1D222B] border border-white/10 p-4 space-y-2">
              <div className="text-[11px] font-mono text-[#E5E2DC]/60 uppercase pb-1 border-b border-white/10 flex justify-between">
                <span>5 Generated Tasks</span>
                <span>G3 AST Mut</span>
              </div>
              {WINNING_TASKS.map((t) => (
                <div
                  key={t.slug}
                  className="flex items-center justify-between text-xs font-mono py-1"
                >
                  <span className="text-[#E5E2DC] truncate pr-2">{t.slug}</span>
                  <span className="text-[#FACC15] font-semibold shrink-0">
                    {t.g3}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
