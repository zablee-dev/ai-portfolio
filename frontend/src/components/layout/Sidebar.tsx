/** Sidebar navigation */
"use client";

import { motion } from "framer-motion";
import { useAutomationStore } from "@/stores/stores";

const NAV = [
  { icon: "⚡", label: "Dashboard", id: "dashboard" },
  { icon: "▶️", label: "Replay", id: "replay" },
  { icon: "🧪", label: "Debug", id: "debug" },
] as const;

interface Props {
  activeView: string;
  onViewChange: (view: string) => void;
}

export default function Sidebar({ activeView, onViewChange }: Props) {
  const connected = useAutomationStore((s) => s.connected);
  const state = useAutomationStore((s) => s.metrics.system_state);

  return (
    <aside className="w-[72px] shrink-0 flex flex-col items-center py-5 gap-2 glass-panel !rounded-2xl">
      {/* Logo */}
      <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-accent to-orange-600 flex items-center justify-center text-lg font-bold text-bg mb-4">
        V
      </div>

      {/* Nav items */}
      {NAV.map((item) => (
        <button
          key={item.id}
          onClick={() => onViewChange(item.id)}
          className={`relative w-11 h-11 rounded-xl flex items-center justify-center text-base transition-all duration-200 ${
            activeView === item.id
              ? "bg-accent/15 text-accent shadow-[0_0_20px_rgba(255,159,90,0.15)]"
              : "text-muted hover:bg-white/5 hover:text-text"
          }`}
          title={item.label}
        >
          {item.icon}
          {activeView === item.id && (
            <motion.div
              layoutId="sidebar-indicator"
              className="absolute -left-[1px] top-2 bottom-2 w-[3px] rounded-full bg-accent"
              transition={{ type: "spring", stiffness: 400, damping: 30 }}
            />
          )}
        </button>
      ))}

      <div className="flex-1" />

      {/* Connection status */}
      <div className="flex flex-col items-center gap-1.5 mb-1">
        <div
          className={`w-2.5 h-2.5 rounded-full ${
            connected ? "bg-success animate-pulse-glow" : "bg-danger"
          }`}
          title={connected ? "Connected" : "Disconnected"}
        />
        <span className="text-[10px] text-muted uppercase tracking-wider">
          {state}
        </span>
      </div>
    </aside>
  );
}
