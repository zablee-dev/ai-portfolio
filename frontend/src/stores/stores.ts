/** Zustand stores for automation state and events */

import { create } from "zustand";
import type { AutomationEvent, Detection, Metrics } from "@/lib/types";

/* ── Automation Store ─────────────────────────────────────────────── */

interface AutomationState {
  metrics: Metrics;
  detections: Detection[];
  cursorPos: [number, number] | null;
  stepLabel: string;
  connected: boolean;
  setMetrics: (m: Partial<Metrics>) => void;
  setDetections: (d: Detection[]) => void;
  setCursor: (pos: [number, number] | null) => void;
  setStepLabel: (label: string) => void;
  setConnected: (c: boolean) => void;
}

export const useAutomationStore = create<AutomationState>((set) => ({
  metrics: {
    total_inputs: 0,
    completed_automations: 0,
    failed_steps: 0,
    current_step: null,
    system_state: "IDLE",
    success_rate: 0,
    retry_count: 0,
  },
  detections: [],
  cursorPos: null,
  stepLabel: "",
  connected: false,
  setMetrics: (m) => set((s) => ({ metrics: { ...s.metrics, ...m } })),
  setDetections: (d) => set({ detections: d }),
  setCursor: (pos) => set({ cursorPos: pos }),
  setStepLabel: (label) => set({ stepLabel: label }),
  setConnected: (c) => set({ connected: c }),
}));

/* ── Event Store ──────────────────────────────────────────────────── */

interface EventState {
  events: AutomationEvent[];
  maxEvents: number;
  addEvent: (e: AutomationEvent) => void;
  clearEvents: () => void;
}

export const useEventStore = create<EventState>((set) => ({
  events: [],
  maxEvents: 500,
  addEvent: (e) =>
    set((s) => ({
      events: [e, ...s.events].slice(0, s.maxEvents),
    })),
  clearEvents: () => set({ events: [] }),
}));
