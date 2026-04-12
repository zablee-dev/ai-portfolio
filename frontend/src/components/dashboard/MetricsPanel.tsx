/** Animated metrics panel */
"use client";

import { motion } from "framer-motion";
import { useAutomationStore } from "@/stores/stores";

function MetricCard({
  label,
  value,
  accent,
  suffix,
}: {
  label: string;
  value: number | string;
  accent?: boolean;
  suffix?: string;
}) {
  return (
    <div
      className={`p-4 rounded-2xl border transition-colors ${
        accent
          ? "bg-gradient-to-b from-accent/12 to-accent/4 border-accent/15"
          : "bg-white/[0.03] border-white/[0.06]"
      }`}
    >
      <span className="block text-xs text-muted mb-1.5">{label}</span>
      <motion.span
        className="block text-2xl font-bold tracking-tight"
        key={String(value)}
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
      >
        {value}
        {suffix && <span className="text-sm text-muted ml-0.5">{suffix}</span>}
      </motion.span>
    </div>
  );
}

function StatusBadge({ state }: { state: string }) {
  const colors: Record<string, string> = {
    IDLE: "bg-white/10 text-muted",
    RUNNING: "bg-signal/15 text-signal",
    ERROR: "bg-danger/15 text-danger",
    WAIT_MANUAL: "bg-warning/15 text-warning",
    RESUME: "bg-signal/15 text-signal",
    DONE: "bg-success/15 text-success",
  };
  const c = colors[state] || colors.IDLE;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold uppercase tracking-wider ${c}`}
    >
      {(state === "RUNNING" || state === "RESUME") && (
        <span className="w-2 h-2 rounded-full bg-current animate-pulse" />
      )}
      {state}
    </span>
  );
}

export default function MetricsPanel() {
  const m = useAutomationStore((s) => s.metrics);

  return (
    <div className="glass-panel p-5">
      <div className="flex items-center justify-between mb-4">
        <div>
          <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-accent-soft">
            Monitoring
          </span>
          <h2 className="text-lg font-bold mt-0.5">Runtime Metrics</h2>
        </div>
        <StatusBadge state={m.system_state} />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <MetricCard label="Total Inputs" value={m.total_inputs} accent />
        <MetricCard label="Completed" value={m.completed_automations} />
        <MetricCard label="Success Rate" value={m.success_rate} suffix="%" />
        <MetricCard label="Failed Steps" value={m.failed_steps} />
        <MetricCard label="Retries" value={m.retry_count} />
        <MetricCard label="Current Step" value={m.current_step || "—"} />
      </div>
    </div>
  );
}
