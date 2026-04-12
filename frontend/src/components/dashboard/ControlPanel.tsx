/** Control panel — browser/workflow selection, CSV upload, start/pause/resume */
"use client";

import { useState, useEffect, useCallback } from "react";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { useAutomationStore } from "@/stores/stores";

export default function ControlPanel() {
  const state = useAutomationStore((s) => s.metrics.system_state);

  const [browsers, setBrowsers] = useState<string[]>([]);
  const [workflows, setWorkflows] = useState<string[]>([]);
  const [browser, setBrowser] = useState("");
  const [workflow, setWorkflow] = useState("");
  const [rowCount, setRowCount] = useState(0);
  const [loading, setLoading] = useState("");
  const [manualName, setManualName] = useState("");
  const [manualEmail, setManualEmail] = useState("");
  const [manualCity, setManualCity] = useState("");

  useEffect(() => {
    api.browsers().then((r) => {
      setBrowsers(r.browsers);
      if (r.browsers.length) setBrowser(r.browsers[0]);
    }).catch(() => {});
    api.workflows().then((r) => {
      setWorkflows(r.workflows);
      if (r.workflows.length) setWorkflow(r.workflows[0]);
    }).catch(() => {});
  }, []);

  const handleCsv = useCallback(async (file: File) => {
    setLoading("csv");
    try {
      const r = await api.uploadCsv(file);
      setRowCount(r.rows);
    } finally {
      setLoading("");
    }
  }, []);

  const handleManual = useCallback(async () => {
    if (!manualName && !manualEmail && !manualCity) return;
    setLoading("manual");
    try {
      const r = await api.manualInput([
        { name: manualName, email: manualEmail, city: manualCity },
      ]);
      setRowCount(r.rows);
      setManualName("");
      setManualEmail("");
      setManualCity("");
    } finally {
      setLoading("");
    }
  }, [manualName, manualEmail, manualCity]);

  const isRunning = state === "RUNNING" || state === "RESUME";
  const isPaused = state === "WAIT_MANUAL";

  return (
    <div className="glass-panel p-5 space-y-5">
      {/* Header */}
      <div>
        <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-accent-soft">
          Configuration
        </span>
        <h2 className="text-lg font-bold mt-0.5">Run Setup</h2>
      </div>

      {/* Selectors */}
      <div className="grid grid-cols-2 gap-3">
        <label className="space-y-1.5">
          <span className="text-xs text-muted">Browser</span>
          <select
            value={browser}
            onChange={(e) => setBrowser(e.target.value)}
            className="w-full bg-black/30 border border-white/[0.08] rounded-xl px-3 py-2.5 text-sm text-text focus:outline-none focus:border-signal/40"
          >
            {browsers.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1.5">
          <span className="text-xs text-muted">Workflow</span>
          <select
            value={workflow}
            onChange={(e) => setWorkflow(e.target.value)}
            className="w-full bg-black/30 border border-white/[0.08] rounded-xl px-3 py-2.5 text-sm text-text focus:outline-none focus:border-signal/40"
          >
            {workflows.map((w) => (
              <option key={w} value={w}>
                {w}
              </option>
            ))}
          </select>
        </label>
      </div>

      {/* CSV Upload */}
      <div className="p-4 rounded-2xl border border-white/[0.06] bg-white/[0.02]">
        <h3 className="text-sm font-semibold mb-2">CSV Intake</h3>
        <div className="flex gap-2">
          <input
            type="file"
            accept=".csv"
            onChange={(e) => e.target.files?.[0] && handleCsv(e.target.files[0])}
            className="flex-1 text-sm bg-black/20 border border-white/[0.06] rounded-xl px-3 py-2 file:mr-3 file:rounded-lg file:border-0 file:bg-white/10 file:text-text file:text-xs file:px-3 file:py-1"
          />
        </div>
        {rowCount > 0 && (
          <p className="mt-2 text-xs text-success">{rowCount} rows loaded</p>
        )}
      </div>

      {/* Manual input */}
      <div className="p-4 rounded-2xl border border-white/[0.06] bg-white/[0.02]">
        <h3 className="text-sm font-semibold mb-2">Manual Input</h3>
        <div className="grid grid-cols-3 gap-2">
          <input
            placeholder="Name"
            value={manualName}
            onChange={(e) => setManualName(e.target.value)}
            className="bg-black/30 border border-white/[0.06] rounded-xl px-3 py-2 text-sm text-text placeholder:text-muted/40 focus:outline-none focus:border-signal/40"
          />
          <input
            placeholder="Email"
            value={manualEmail}
            onChange={(e) => setManualEmail(e.target.value)}
            className="bg-black/30 border border-white/[0.06] rounded-xl px-3 py-2 text-sm text-text placeholder:text-muted/40 focus:outline-none focus:border-signal/40"
          />
          <input
            placeholder="City"
            value={manualCity}
            onChange={(e) => setManualCity(e.target.value)}
            className="bg-black/30 border border-white/[0.06] rounded-xl px-3 py-2 text-sm text-text placeholder:text-muted/40 focus:outline-none focus:border-signal/40"
          />
        </div>
        <button
          onClick={handleManual}
          disabled={loading === "manual"}
          className="mt-2 w-full py-2 rounded-xl bg-white/[0.06] text-sm font-semibold hover:bg-white/10 transition-colors disabled:opacity-50"
        >
          Add Row
        </button>
      </div>

      {/* Action buttons */}
      <div className="grid grid-cols-2 gap-3">
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => api.start(browser, workflow)}
          disabled={isRunning || !rowCount}
          className="py-3 rounded-2xl font-bold text-sm bg-gradient-to-r from-signal to-blue-500 text-white shadow-[0_8px_24px_rgba(59,130,246,0.25)] disabled:opacity-40 disabled:shadow-none transition"
        >
          ▶ Start Run
        </motion.button>

        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => (isRunning ? api.pause() : api.resume())}
          disabled={!isRunning && !isPaused}
          className={`py-3 rounded-2xl font-bold text-sm transition disabled:opacity-40 ${
            isRunning
              ? "bg-warning/15 text-warning hover:bg-warning/25"
              : "bg-success/15 text-success hover:bg-success/25"
          }`}
        >
          {isRunning ? "⏸ Pause" : "▶ Resume"}
        </motion.button>

        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => api.override()}
          disabled={!isPaused}
          className="py-3 rounded-2xl font-bold text-sm bg-danger/15 text-danger hover:bg-danger/25 transition disabled:opacity-40"
        >
          ⚡ Override
        </motion.button>

        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={async () => {
            try {
              const res = await fetch(api.outputUrl);
              if (!res.ok) {
                alert("No output file yet — run an automation first.");
                return;
              }
              const blob = await res.blob();
              const url = URL.createObjectURL(blob);
              const a = document.createElement("a");
              a.href = url;
              a.download = "automation_output.csv";
              a.click();
              URL.revokeObjectURL(url);
            } catch {
              alert("Could not download — is the backend running?");
            }
          }}
          className="py-3 rounded-2xl font-bold text-sm bg-white/[0.06] text-center hover:bg-white/10 transition"
        >
          ↓ Download CSV
        </motion.button>
      </div>
    </div>
  );
}
