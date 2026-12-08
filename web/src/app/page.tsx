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
      "End-to-end walkthrough of factory run, the Rich TUI dashboard, Harbor nop (0.0) & oracle (1.0) validation in Docker, and evidence generation.",
  },
  {
    id: "k1UHbKVKVLA",
    label: "Pitch Deck Walkthrough",
    duration: "2:14",
    title: "fail2pass — Track 1 Coding Task Factory | Pitch Deck Walkthrough",
    summary:
      "Architecture overview covering 5-bucket feature diversity, 7 hard blocking gates vs. 4 scored diagnostic gates, and Linux x86_64 verification.",
  },
] as const;

const STEPS = [
  {
    num: "01",
    title: "Profile & AST Map",
    desc: "Verifies 2,434 baseline tests pass 3/3 times, then indexes 17 Click modules and 367 symbols via Python AST.",
    accent: "text-sky-400 border-sky-400/30 bg-sky-400/10",
  },
  {
    num: "02",
    title: "5-Bucket Propose",
    desc: "Generates distinct new-feature specs across 5 change categories and rejects duplicates or upstream features (G7/G8).",
    accent: "text-indigo-400 border-indigo-400/30 bg-indigo-400/10",
  },
  {
    num: "03",
    title: "Harbor 0.25 Packaging",
    desc: "Authors agent-only instruction.md, reference solve.sh patch, fail_to_pass tests, and isolated Dockerfiles with 0 manual edits.",
    accent: "text-cyan-400 border-cyan-400/30 bg-cyan-400/10",
  },
  {
    num: "04",
    title: "Fail-Closed Docker Gates",
    desc: "Validates nop (0.0), oracle (1.0), 3× repeatability, offline hygiene, and scores 7-op AST mutation & LLM spec alignment.",
    accent: "text-emerald-400 border-emerald-400/30 bg-emerald-400/10",
  },
];

export default function LandingPage() {
  const [activeVideoIdx, setActiveVideoIdx] = useState(0);
  const activeVideo = VIDEOS[activeVideoIdx];

  return (
    <div className="min-h-screen bg-[#070B12] text-slate-100 relative overflow-x-hidden">
      {/* Ambient radial glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-x-0 top-0 h-[520px] bg-[radial-gradient(ellipse_at_top,rgba(56,189,248,0.14),rgba(99,102,241,0.06)_45%,transparent_75%)]"
      />

      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#070B12]/80 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-5 sm:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="h-8 w-8 rounded-lg bg-gradient-to-br from-sky-400 to-indigo-500 flex items-center justify-center font-mono text-xs font-bold text-slate-950 shadow-lg shadow-sky-500/20">
              f2p
            </span>
            <span className="font-display font-semibold tracking-tight text-white">
              fail2pass
            </span>
            <span className="hidden sm:inline-block text-xs font-mono text-slate-400 border-l border-slate-800 pl-3">
              Innodata AI Hackathon · Track 1
            </span>
          </div>

          <nav className="flex items-center gap-3">
            <a
              href="#demo-video"
              className="hidden sm:inline-block px-3 py-1.5 text-sm text-slate-300 hover:text-white transition-colors"
            >
              Demo Video
            </a>
            <a
              href="https://github.com/santhoshkumar0918/innodata-coding-task-factory"
              target="_blank"
              rel="noreferrer"
              className="hidden sm:inline-block px-3 py-1.5 text-sm text-slate-300 hover:text-white transition-colors"
            >
              GitHub
            </a>
            <Link
              href="/workbench"
              className="px-4 py-2 rounded-lg bg-sky-400 hover:bg-sky-300 text-slate-950 text-sm font-semibold transition-all shadow-lg shadow-sky-500/20"
            >
              Open Live Workbench →
            </Link>
          </nav>
        </div>
      </header>

      <main className="relative z-10 max-w-6xl mx-auto px-5 sm:px-8">
        {/* Hero Section */}
        <section className="pt-16 pb-14 sm:pt-24 sm:pb-20 text-center space-y-8">
          <div className="inline-flex items-center gap-2 rounded-full border border-sky-400/30 bg-sky-400/10 px-4 py-1.5 text-xs font-mono text-sky-300">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
            <span>Shortlisted Top Performing Team · Harbor 0.25.x Verified</span>
          </div>

          <div className="space-y-5 max-w-4xl mx-auto">
            <h1 className="font-display text-4xl sm:text-6xl font-bold tracking-tight text-white leading-[1.08]">
              Automated{" "}
              <span className="bg-gradient-to-r from-sky-400 via-cyan-300 to-indigo-400 bg-clip-text text-transparent">
                Coding Task Factory
              </span>{" "}
              for Real-World AI Benchmarks
            </h1>
            <p className="text-base sm:text-lg text-slate-300 max-w-2xl mx-auto leading-relaxed">
              Turns an unmodified open-source repository (
              <code className="text-sky-300 font-mono">pallets/click 8.5.1</code>
              ) into <strong className="text-white">5 distinct, Docker-validated</strong>{" "}
              new-feature Harbor tasks — generating specs, tests, and reference
              patches with zero manual task edits.
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-4">
            <Link
              href="/workbench"
              className="px-6 py-3.5 rounded-xl bg-gradient-to-r from-sky-400 to-cyan-300 hover:from-sky-300 hover:to-cyan-200 text-slate-950 font-semibold text-sm sm:text-base shadow-xl shadow-sky-500/25 transition-all"
            >
              Launch Interactive Workbench →
            </Link>
            <a
              href="#demo-video"
              className="px-6 py-3.5 rounded-xl border border-slate-700 bg-slate-900/70 hover:bg-slate-800 text-slate-100 font-medium text-sm sm:text-base transition-all"
            >
              Watch Live Demo Video
            </a>
          </div>

          {/* Proof Strip */}
          <div className="pt-6 grid grid-cols-2 sm:grid-cols-4 gap-4 max-w-3xl mx-auto">
            {[
              { value: "5 / 5", label: "Hard Blocking Gates Pass", color: "text-emerald-400" },
              { value: "0", label: "Manual Task Edits", color: "text-sky-400" },
              { value: "2,434", label: "Regression Tests Verified", color: "text-indigo-300" },
              { value: "11", label: "Quality Gates (G0–G8c)", color: "text-cyan-300" },
            ].map((stat) => (
              <div
                key={stat.label}
                className="rounded-xl border border-slate-800/90 bg-[#0E1522]/80 p-4 backdrop-blur"
              >
                <div className={`font-display text-2xl sm:text-3xl font-bold ${stat.color}`}>
                  {stat.value}
                </div>
                <div className="mt-1 text-xs text-slate-400">{stat.label}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Embedded Demo Video Section */}
        <section id="demo-video" className="py-10 sm:py-14 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div className="space-y-1.5">
              <p className="text-xs font-mono uppercase tracking-widest text-sky-400">
                Video Walkthrough
              </p>
              <h2 className="font-display text-2xl sm:text-3xl font-bold text-white">
                See the Task Factory in Action
              </h2>
            </div>

            <div className="flex flex-wrap gap-2">
              {VIDEOS.map((v, idx) => (
                <button
                  key={v.id}
                  onClick={() => setActiveVideoIdx(idx)}
                  className={`px-3.5 py-2 rounded-lg text-xs font-mono transition-all ${
                    activeVideoIdx === idx
                      ? "bg-sky-400 text-slate-950 font-semibold shadow-md shadow-sky-500/20"
                      : "bg-[#0E1522] text-slate-300 border border-slate-800 hover:border-slate-600"
                  }`}
                >
                  {v.label} ({v.duration})
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-[#0E1522] p-3 sm:p-4 shadow-2xl shadow-black/50 space-y-4">
            <div className="aspect-video w-full overflow-hidden rounded-xl bg-black border border-slate-800">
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
                <h3 className="text-sm sm:text-base font-semibold text-white">
                  {activeVideo.title}
                </h3>
                <p className="text-xs sm:text-sm text-slate-400">
                  {activeVideo.summary}
                </p>
              </div>
              <div className="flex shrink-0 gap-2">
                <a
                  href={`https://www.youtube.com/watch?v=${activeVideo.id}`}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3.5 py-2 rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 text-xs font-mono text-sky-300 transition-colors"
                >
                  Open on YouTube ↗
                </a>
                <a
                  href="https://www.youtube.com/playlist?list=PLCcdKb-Nc-_8"
                  target="_blank"
                  rel="noreferrer"
                  className="px-3.5 py-2 rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 text-xs font-mono text-slate-300 transition-colors"
                >
                  Full Playlist ↗
                </a>
              </div>
            </div>
          </div>
        </section>

        {/* How It Works */}
        <section className="py-12 space-y-6">
          <div className="space-y-1.5">
            <p className="text-xs font-mono uppercase tracking-widest text-indigo-400">
              Pipeline Architecture
            </p>
            <h2 className="font-display text-2xl sm:text-3xl font-bold text-white">
              Four Stages, Zero Manual Fixes
            </h2>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {STEPS.map((s) => (
              <div
                key={s.num}
                className="rounded-xl border border-slate-800 bg-[#0E1522] p-5 space-y-3 hover:border-slate-700 transition-colors"
              >
                <span
                  className={`inline-block px-2.5 py-1 rounded-md border font-mono text-xs font-semibold ${s.accent}`}
                >
                  Stage {s.num}
                </span>
                <h3 className="font-display text-lg font-semibold text-white">
                  {s.title}
                </h3>
                <p className="text-sm text-slate-400 leading-relaxed">
                  {s.desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="py-12 pb-20">
          <div className="rounded-2xl border border-sky-400/25 bg-gradient-to-r from-[#0E1829] via-[#101C33] to-[#0E1829] p-8 sm:p-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
            <div className="space-y-2 max-w-xl">
              <h2 className="font-display text-2xl sm:text-3xl font-bold text-white">
                Explore the 5 Generated Harbor Tasks
              </h2>
              <p className="text-sm sm:text-base text-slate-300">
                Inspect every <code className="text-sky-300">instruction.md</code>,
                reference patch diff, AST mutation kill meter, live{" "}
                <code className="text-sky-300">G6</code> hygiene runner, and
                downloadable Harbor packages in the interactive workbench.
              </p>
            </div>
            <Link
              href="/workbench"
              className="shrink-0 px-6 py-3.5 rounded-xl bg-sky-400 hover:bg-sky-300 text-slate-950 font-semibold text-sm sm:text-base shadow-lg shadow-sky-500/20 transition-all"
            >
              Open Live Workbench →
            </Link>
          </div>
        </section>
      </main>
    </div>
  );
}
