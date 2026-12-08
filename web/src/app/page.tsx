"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";

import logo from "@/assets/f2p-icon.png";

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
  const [theaterOpen, setTheaterOpen] = useState(false);
  const activeVideo = VIDEOS[activeVideoIdx];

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
        <div className="w-full px-6 lg:px-12 xl:px-16 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Image
              src={logo}
              alt="fail2pass logo"
              width={32}
              height={32}
              priority
              className="h-8 w-8 rounded-md"
            />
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
              className="px-4 py-2 rounded-lg bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] text-sm font-bold transition-all"
            >
              Open Workbench →
            </Link>
          </nav>
        </div>
      </header>

      <main className="w-full">
        {/* Band 1: Full-Width Hero (5/7 Split: Thesis Left, Large Playable Video Theatre Right) */}
        <section className="w-full border-b border-white/10">
          <div className="w-full px-6 lg:px-12 xl:px-16 py-12 lg:py-16 grid lg:grid-cols-12 gap-8 lg:gap-10 items-center">
            {/* Left 5 cols: Storytelling Thesis & Primary CTA */}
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
                    href="/workbench"
                    className="px-6 py-3.5 rounded-xl bg-[#FACC15] hover:bg-[#FDE047] text-[#1D222B] font-bold text-sm sm:text-base transition-all shadow-lg shadow-black/25"
                  >
                    Launch Live Workbench →
                  </Link>
                  <button
                    onClick={() => setTheaterOpen(true)}
                    className="px-5 py-3.5 rounded-xl border border-[#E5E2DC]/30 hover:border-[#FACC15] hover:text-[#FACC15] text-[#E5E2DC] font-medium text-sm sm:text-base transition-all"
                  >
                    ⤢ Expand Demo Video
                  </button>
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

            {/* Right 7 cols: Putty Grey Framed YouTube Video Theatre + Pop-out Button */}
            <div className="lg:col-span-7">
              <div className="rounded-2xl bg-[#E5E2DC] text-[#1D222B] p-3.5 sm:p-4 shadow-2xl shadow-black/40 space-y-3">
                {/* Top Video Controls Bar */}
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

                {/* 16:9 Embedded Player */}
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

                {/* Bottom Video Meta & Links */}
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

        {/* Band 2: Harbor Proof Strip (Compact Fail -> Pass Contract) */}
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
            <div className="flex items-center justify-between gap-3 md:pl-2">
              <span className="text-[#FACC15]">
                G3 7-Op AST Mutation: 33%–80% (avg 63%)
              </span>
              <Link
                href="/workbench"
                className="text-white underline underline-offset-4 hover:text-[#FACC15]"
              >
                Verify live →
              </Link>
            </div>
          </div>
        </section>

        {/* Band 3: Full-Width Putty Grey Pipeline & Gate Architecture */}
        <section id="pipeline" className="w-full bg-[#E5E2DC] text-[#1D222B] border-b border-[#1D222B]/15">
          <div className="w-full px-6 lg:px-12 xl:px-16 py-16 grid lg:grid-cols-12 gap-10 items-start">
            <div className="lg:col-span-4 space-y-5">
              <p className="text-xs font-mono uppercase tracking-widest text-[#1D222B]/65 font-semibold">
                How The Factory Works
              </p>
              <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight leading-tight">
                Four automated stages. Fail-closed at every gate.
              </h2>
              <p className="text-sm sm:text-base text-[#1D222B]/80 leading-relaxed">
                Every candidate starts from the unmodified base commit. Any
                failure in a hard blocking gate rejects the candidate
                automatically; scored diagnostic signals are logged transparently
                in the evidence report.
              </p>

              <div id="gates" className="space-y-2.5 pt-2 text-xs">
                <div className="p-3.5 rounded-xl bg-[#1D222B] text-[#F4F3EF] space-y-1">
                  <div className="font-mono font-bold text-[#FACC15]">
                    7 Hard Blocking Gates (5/5 Pass)
                  </div>
                  <div className="text-[#E5E2DC]/80">
                    G0 Baseline · G1 nop (0.0) · G2 oracle (1.0) · G5 3× Repeat ·
                    G6 Hygiene · G7 Upstream Novelty · G8 5-Bucket Diversity
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-[#D6D2CA] border border-[#1D222B]/15 space-y-1">
                  <div className="font-mono font-bold text-[#1D222B]">
                    4 Scored Diagnostic Gates
                  </div>
                  <div className="text-[#1D222B]/80">
                    G3 7-Op AST Mutation · G4 LLM Spec Judge · G8b Solvability ·
                    G8c Alternative-Solution Check
                  </div>
                </div>
              </div>
            </div>

            <div className="lg:col-span-8 grid sm:grid-cols-2 gap-4">
              {STAGES.map((s) => (
                <div
                  key={s.num}
                  className="rounded-2xl bg-[#1D222B] text-[#F4F3EF] p-6 space-y-3 flex flex-col justify-between shadow-lg"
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
                className="group rounded-2xl bg-[#151920] border border-white/10 hover:border-[#FACC15] hover:-translate-y-0.5 p-5 flex flex-col justify-between gap-4 transition-all"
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
                    0{idx + 1} · {v.label} ({v.duration})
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
