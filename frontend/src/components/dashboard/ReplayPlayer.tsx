/** Replay player — step-by-step automation playback from trace data */
"use client";

import { useState, useEffect, useRef } from "react";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import type { TraceRun, TraceManifest, StepTrace } from "@/lib/types";

export default function ReplayPlayer() {
  const [runs, setRuns] = useState<TraceRun[]>([]);
  const [selectedRun, setSelectedRun] = useState<string>("");
  const [manifest, setManifest] = useState<TraceManifest | null>(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Load runs list
  useEffect(() => {
    api.traces().then((r) => setRuns(r.runs)).catch(() => {});
  }, []);

  // Load selected run
  useEffect(() => {
    if (!selectedRun) return;
    api.trace(selectedRun).then((m) => {
      setManifest(m);
      setCurrentIdx(0);
      setPlaying(false);
    }).catch(() => {});
  }, [selectedRun]);

  // Auto-play
  useEffect(() => {
    if (!playing || !manifest) return;
    const step = manifest.steps[currentIdx];
    const delay = step ? Math.max(300, step.duration_ms / speed) : 1000;

    timerRef.current = setTimeout(() => {
      if (currentIdx < manifest.steps.length - 1) {
        setCurrentIdx((i) => i + 1);
      } else {
        setPlaying(false);
      }
    }, delay);

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [playing, currentIdx, manifest, speed]);

  const step: StepTrace | null = manifest?.steps[currentIdx] ?? null;

  return (
    <div className="glass-panel p-5 space-y-4">
      <div>
        <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-accent-soft">
          Replay
        </span>
        <h2 className="text-lg font-bold mt-0.5">Automation Replay</h2>
      </div>

      {/* Run selector */}
      <select
        value={selectedRun}
        onChange={(e) => setSelectedRun(e.target.value)}
        className="w-full bg-black/30 border border-white/[0.08] rounded-xl px-3 py-2.5 text-sm text-text focus:outline-none focus:border-signal/40"
      >
        <option value="">Select a recorded run…</option>
        {runs.map((r) => (
          <option key={r.run_id} value={r.run_id}>
            {r.run_id} — {r.started_at} ({r.step_count} steps, {r.status})
          </option>
        ))}
      </select>

      {manifest && step && (
        <>
          {/* Timeline scrubber */}
          <div className="space-y-2">
            <input
              type="range"
              min={0}
              max={manifest.steps.length - 1}
              value={currentIdx}
              onChange={(e) => {
                setCurrentIdx(Number(e.target.value));
                setPlaying(false);
              }}
              className="w-full accent-accent"
            />
            <div className="flex items-center justify-between text-xs text-muted">
              <span>
                Step {currentIdx + 1} / {manifest.steps.length}
              </span>
              <span>{step.step_id}</span>
            </div>
          </div>

          {/* Controls */}
          <div className="flex items-center gap-2">
            <button
              onClick={() => setCurrentIdx(Math.max(0, currentIdx - 1))}
              className="px-3 py-1.5 rounded-lg bg-white/[0.06] text-sm hover:bg-white/10 transition"
            >
              ◀
            </button>
            <motion.button
              whileTap={{ scale: 0.95 }}
              onClick={() => setPlaying(!playing)}
              className={`px-5 py-1.5 rounded-lg font-semibold text-sm transition ${
                playing
                  ? "bg-warning/15 text-warning"
                  : "bg-signal/15 text-signal"
              }`}
            >
              {playing ? "⏸ Pause" : "▶ Play"}
            </motion.button>
            <button
              onClick={() =>
                setCurrentIdx(
                  Math.min(manifest.steps.length - 1, currentIdx + 1)
                )
              }
              className="px-3 py-1.5 rounded-lg bg-white/[0.06] text-sm hover:bg-white/10 transition"
            >
              ▶
            </button>

            <div className="ml-auto flex gap-1">
              {[0.5, 1, 2, 4].map((s) => (
                <button
                  key={s}
                  onClick={() => setSpeed(s)}
                  className={`px-2 py-1 rounded text-xs transition ${
                    speed === s
                      ? "bg-accent/20 text-accent"
                      : "text-muted hover:text-text"
                  }`}
                >
                  {s}x
                </button>
              ))}
            </div>
          </div>

          {/* Frame display */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <span className="text-[10px] text-muted uppercase mb-1 block">
                Before
              </span>
              <div className="rounded-xl overflow-hidden bg-black/30 aspect-video">
                {step.frame_before && (
                  /* eslint-disable-next-line @next/next/no-img-element */
                  <img
                    src={api.traceFrame(
                      manifest.run_id,
                      step.frame_before.replace("frames/", "")
                    )}
                    alt="Before"
                    className="w-full h-full object-contain"
                  />
                )}
              </div>
            </div>
            <div>
              <span className="text-[10px] text-muted uppercase mb-1 block">
                After
              </span>
              <div className="rounded-xl overflow-hidden bg-black/30 aspect-video">
                {step.frame_after && (
                  /* eslint-disable-next-line @next/next/no-img-element */
                  <img
                    src={api.traceFrame(
                      manifest.run_id,
                      step.frame_after.replace("frames/", "")
                    )}
                    alt="After"
                    className="w-full h-full object-contain"
                  />
                )}
              </div>
            </div>
          </div>

          {/* Step details */}
          <div className="grid grid-cols-3 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.05]">
              <span className="text-muted block mb-1">Action</span>
              <span className="font-semibold">{step.action_type || "—"}</span>
            </div>
            <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.05]">
              <span className="text-muted block mb-1">Duration</span>
              <span className="font-semibold">{step.duration_ms}ms</span>
            </div>
            <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.05]">
              <span className="text-muted block mb-1">Status</span>
              <span
                className={`font-semibold ${
                  step.success ? "text-success" : "text-danger"
                }`}
              >
                {step.success ? "✓ Pass" : "✗ Fail"}
              </span>
            </div>
          </div>

          {/* Verification scores */}
          {step.verification && Object.keys(step.verification).length > 0 && (
            <div className="p-3 rounded-xl bg-black/20 border border-white/[0.04]">
              <span className="text-[10px] text-muted uppercase block mb-2">
                Verification Scores
              </span>
              <pre className="text-[11px] text-muted/80 font-mono whitespace-pre-wrap">
                {JSON.stringify(step.verification, null, 2)}
              </pre>
            </div>
          )}
        </>
      )}

      {!manifest && (
        <p className="text-center text-sm text-muted/40 py-8">
          Select a recorded run to replay
        </p>
      )}
    </div>
  );
}
