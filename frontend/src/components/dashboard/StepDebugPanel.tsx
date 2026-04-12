/** Step debug panel — click any step to see frame, detections, decision, verification */
"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { api } from "@/lib/api";
import type { TraceRun, TraceManifest, StepTrace } from "@/lib/types";

export default function StepDebugPanel() {
  const [runs, setRuns] = useState<TraceRun[]>([]);
  const [selectedRun, setSelectedRun] = useState("");
  const [manifest, setManifest] = useState<TraceManifest | null>(null);
  const [selectedStep, setSelectedStep] = useState<number | null>(null);

  useEffect(() => {
    api.traces().then((r) => setRuns(r.runs)).catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedRun) return;
    api.trace(selectedRun).then((m) => {
      setManifest(m);
      setSelectedStep(null);
    }).catch(() => {});
  }, [selectedRun]);

  const step: StepTrace | null =
    manifest && selectedStep !== null ? manifest.steps[selectedStep] : null;

  return (
    <div className="glass-panel p-5 space-y-4">
      <div>
        <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-accent-soft">
          Debugging
        </span>
        <h2 className="text-lg font-bold mt-0.5">Step Inspector</h2>
      </div>

      <select
        value={selectedRun}
        onChange={(e) => setSelectedRun(e.target.value)}
        className="w-full bg-black/30 border border-white/[0.08] rounded-xl px-3 py-2.5 text-sm text-text focus:outline-none focus:border-signal/40"
      >
        <option value="">Select run…</option>
        {runs.map((r) => (
          <option key={r.run_id} value={r.run_id}>
            {r.run_id} — {r.step_count} steps
          </option>
        ))}
      </select>

      {manifest && (
        <div className="flex gap-4">
          {/* Step list */}
          <div className="w-48 shrink-0 space-y-1 max-h-[600px] overflow-y-auto">
            {manifest.steps.map((s, i) => (
              <button
                key={i}
                onClick={() => setSelectedStep(i)}
                className={`w-full text-left px-3 py-2 rounded-lg text-xs transition ${
                  selectedStep === i
                    ? "bg-accent/15 text-accent border border-accent/20"
                    : "bg-white/[0.03] hover:bg-white/[0.06] border border-transparent"
                }`}
              >
                <div className="flex items-center gap-1.5">
                  <span
                    className={`w-2 h-2 rounded-full shrink-0 ${
                      s.success ? "bg-success" : s.error ? "bg-danger" : "bg-muted/30"
                    }`}
                  />
                  <span className="font-medium truncate">{s.step_id}</span>
                </div>
                <span className="text-muted/60 text-[10px]">
                  {s.duration_ms}ms · {s.action_type}
                </span>
              </button>
            ))}
          </div>

          {/* Detail view */}
          <AnimatePresence mode="wait">
            {step && (
              <motion.div
                key={selectedStep}
                initial={{ opacity: 0, x: 12 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -12 }}
                className="flex-1 space-y-3 min-w-0"
              >
                {/* Frames */}
                <div className="grid grid-cols-2 gap-2">
                  {["before", "after"].map((tag) => {
                    const frame =
                      tag === "before" ? step.frame_before : step.frame_after;
                    return (
                      <div key={tag}>
                        <span className="text-[10px] text-muted uppercase block mb-1">
                          {tag}
                        </span>
                        <div className="rounded-lg overflow-hidden bg-black/30 aspect-video">
                          {frame && (
                            /* eslint-disable-next-line @next/next/no-img-element */
                            <img
                              src={api.traceFrame(
                                manifest.run_id,
                                frame.replace("frames/", "")
                              )}
                              alt={tag}
                              className="w-full h-full object-contain"
                            />
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Detections */}
                <div className="p-3 rounded-xl bg-black/20 border border-white/[0.04]">
                  <span className="text-[10px] text-muted uppercase block mb-2">
                    Detections ({step.candidate_count} candidates)
                  </span>
                  {step.detections.length > 0 ? (
                    <pre className="text-[11px] text-muted/80 font-mono whitespace-pre-wrap max-h-32 overflow-y-auto">
                      {JSON.stringify(step.detections, null, 2)}
                    </pre>
                  ) : (
                    <span className="text-xs text-muted/40">No detection data</span>
                  )}
                </div>

                {/* Decision */}
                {step.best_candidate && (
                  <div className="p-3 rounded-xl bg-accent/5 border border-accent/10">
                    <span className="text-[10px] text-accent uppercase block mb-2">
                      ⚡ Why This Was Chosen
                    </span>
                    <pre className="text-[11px] text-accent-soft/80 font-mono whitespace-pre-wrap">
                      {JSON.stringify(step.best_candidate, null, 2)}
                    </pre>
                  </div>
                )}

                {/* Verification */}
                <div className="p-3 rounded-xl bg-black/20 border border-white/[0.04]">
                  <span className="text-[10px] text-muted uppercase block mb-2">
                    Verification
                  </span>
                  <pre className="text-[11px] text-muted/80 font-mono whitespace-pre-wrap">
                    {JSON.stringify(step.verification, null, 2)}
                  </pre>
                </div>

                {/* Summary */}
                <div className="grid grid-cols-4 gap-2 text-xs">
                  {[
                    ["Action", step.action_type],
                    ["Duration", `${step.duration_ms}ms`],
                    ["Retries", String(step.retry_count)],
                    [
                      "Result",
                      step.success ? "✓ Pass" : step.error || "✗ Fail",
                    ],
                  ].map(([label, value]) => (
                    <div
                      key={label}
                      className="p-2 rounded-lg bg-white/[0.03] border border-white/[0.05]"
                    >
                      <span className="text-muted block text-[10px]">{label}</span>
                      <span className="font-semibold">{value}</span>
                    </div>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {!step && (
            <div className="flex-1 flex items-center justify-center text-sm text-muted/40">
              Click a step to inspect
            </div>
          )}
        </div>
      )}
    </div>
  );
}
