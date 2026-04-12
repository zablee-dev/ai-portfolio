"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useWebSocket } from "@/hooks/useWebSocket";
import Sidebar from "@/components/layout/Sidebar";
import LiveScreenView from "@/components/dashboard/LiveScreenView";
import MetricsPanel from "@/components/dashboard/MetricsPanel";
import EventTimeline from "@/components/dashboard/EventTimeline";
import ControlPanel from "@/components/dashboard/ControlPanel";
import ReplayPlayer from "@/components/dashboard/ReplayPlayer";
import StepDebugPanel from "@/components/dashboard/StepDebugPanel";

function DashboardView() {
  return (
    <div className="grid grid-cols-[1fr_420px] gap-4 h-full">
      <div className="space-y-4 min-h-0">
        <LiveScreenView />
        <div className="grid grid-cols-2 gap-4">
          <MetricsPanel />
          <ControlPanel />
        </div>
      </div>
      <div className="min-h-0">
        <EventTimeline />
      </div>
    </div>
  );
}

function ReplayView() {
  return <ReplayPlayer />;
}

function DebugView() {
  return <StepDebugPanel />;
}

const VIEWS: Record<string, () => React.ReactNode> = {
  dashboard: DashboardView,
  replay: ReplayView,
  debug: DebugView,
};

export default function Home() {
  const [mounted, setMounted] = useState(false);
  useWebSocket();
  const [activeView, setActiveView] = useState("dashboard");
  const ViewComponent = VIEWS[activeView] || DashboardView;

  useEffect(() => { setMounted(true); }, []);

  if (!mounted) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#060a13]">
        <div className="w-8 h-8 border-2 border-indigo-500/30 border-t-indigo-500 rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div className="flex h-screen p-3 gap-3">
      <Sidebar activeView={activeView} onViewChange={setActiveView} />

      <main className="flex-1 min-h-0 overflow-y-auto">
        {/* Header */}
        <div className="mb-4 px-1">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-extrabold tracking-tight">
              Vision RPA
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-accent/15 text-accent">
              AI Platform
            </span>
          </div>
          <p className="text-sm text-muted mt-1">
            AI-powered browser automation via computer vision — no Selenium, no
            DOM access.
          </p>
        </div>

        <AnimatePresence mode="wait">
          <motion.div
            key={activeView}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2 }}
          >
            <ViewComponent />
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  );
}
