/** Real-time event timeline with animated entries */
"use client";

import { motion, AnimatePresence } from "framer-motion";
import { useEventStore } from "@/stores/stores";
import { useState } from "react";

const TYPE_COLORS: Record<string, string> = {
  step_started: "bg-signal/20 text-signal",
  step_completed: "bg-success/20 text-success",
  step_failed: "bg-danger/20 text-danger",
  step_skipped: "bg-warning/20 text-warning",
  metrics_update: "bg-white/10 text-muted",
  state_changed: "bg-accent/20 text-accent",
  run_started: "bg-signal/25 text-signal",
  run_completed: "bg-success/25 text-success",
  run_failed: "bg-danger/25 text-danger",
  action_click: "bg-accent/15 text-accent-soft",
  action_type: "bg-accent/15 text-accent-soft",
  verification_passed: "bg-success/15 text-success",
  verification_failed: "bg-danger/15 text-danger",
  healing_triggered: "bg-warning/20 text-warning",
  healing_completed: "bg-success/15 text-success",
  csv_exported: "bg-success/20 text-success",
};

export default function EventTimeline() {
  const events = useEventStore((s) => s.events);
  const [filter, setFilter] = useState("");
  const [expanded, setExpanded] = useState<number | null>(null);

  const filtered = filter
    ? events.filter((e) => e.event_type.includes(filter))
    : events;

  return (
    <div className="glass-panel p-5 flex flex-col h-full">
      <div className="flex items-center justify-between mb-3">
        <div>
          <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-accent-soft">
            Telemetry
          </span>
          <h2 className="text-lg font-bold mt-0.5">Event Stream</h2>
        </div>
        <span className="text-xs text-muted">{events.length} events</span>
      </div>

      {/* Filter */}
      <input
        type="text"
        placeholder="Filter events…"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
        className="w-full mb-3 bg-black/30 border border-white/[0.08] rounded-xl px-3 py-2 text-sm text-text placeholder:text-muted/50 focus:outline-none focus:border-signal/40"
      />

      {/* Event list */}
      <div className="flex-1 overflow-y-auto space-y-1.5 min-h-0 max-h-[500px]">
        <AnimatePresence initial={false}>
          {filtered.slice(0, 200).map((evt, i) => {
            const color = TYPE_COLORS[evt.event_type] || "bg-white/5 text-muted";
            const isExpanded = expanded === i;

            return (
              <motion.div
                key={`${evt.ts}-${i}`}
                initial={{ opacity: 0, x: -16 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: 0.15 }}
                className="rounded-lg bg-black/20 border border-white/[0.04] cursor-pointer hover:border-white/[0.08] transition-colors"
                onClick={() => setExpanded(isExpanded ? null : i)}
              >
                <div className="flex items-center gap-2 px-3 py-2">
                  <span
                    className={`shrink-0 px-2 py-0.5 rounded-md text-[10px] font-bold uppercase ${color}`}
                  >
                    {evt.event_type.replace(/_/g, " ")}
                  </span>

                  {evt.confidence > 0 && (
                    <span className="text-[10px] text-muted">
                      {Math.round(evt.confidence * 100)}%
                    </span>
                  )}

                  <span className="ml-auto text-[10px] text-muted/60 font-mono">
                    {new Date(evt.ts).toLocaleTimeString()}
                  </span>
                </div>

                {/* Expanded payload */}
                <AnimatePresence>
                  {isExpanded && (
                    <motion.pre
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      className="overflow-hidden px-3 pb-2 text-[11px] text-muted/80 font-mono whitespace-pre-wrap"
                    >
                      {JSON.stringify(evt.payload, null, 2)}
                    </motion.pre>
                  )}
                </AnimatePresence>
              </motion.div>
            );
          })}
        </AnimatePresence>

        {filtered.length === 0 && (
          <p className="text-center text-sm text-muted/40 py-8">
            No events yet
          </p>
        )}
      </div>
    </div>
  );
}
