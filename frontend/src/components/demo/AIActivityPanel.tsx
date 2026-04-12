"use client";

import { motion, AnimatePresence } from "framer-motion";

export interface ActivityStep {
  id: string;
  text: string;
  status: "pending" | "active" | "done" | "error";
  detail?: string;
}

function StatusIcon({ status }: { status: ActivityStep["status"] }) {
  if (status === "done") {
    return (
      <motion.div
        initial={{ scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ type: "spring", stiffness: 500, damping: 20 }}
        className="w-5 h-5 rounded-full bg-emerald-500/20 flex items-center justify-center shrink-0"
      >
        <svg width="11" height="11" viewBox="0 0 12 12" fill="none">
          <path
            d="M2.5 6L5 8.5L9.5 3.5"
            stroke="#22C55E"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </motion.div>
    );
  }

  if (status === "active") {
    return (
      <div className="w-5 h-5 rounded-full bg-indigo-500/20 flex items-center justify-center shrink-0 relative">
        <motion.div
          animate={{ scale: [1, 1.5, 1], opacity: [0.6, 0, 0.6] }}
          transition={{ duration: 1.5, repeat: Infinity }}
          className="absolute inset-0 rounded-full bg-indigo-500/30"
        />
        <div className="w-2 h-2 rounded-full bg-indigo-400" />
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="w-5 h-5 rounded-full bg-red-500/20 flex items-center justify-center shrink-0">
        <span className="text-red-400 text-[10px] font-bold">✗</span>
      </div>
    );
  }

  return (
    <div className="w-5 h-5 rounded-full bg-white/5 flex items-center justify-center shrink-0">
      <div className="w-1.5 h-1.5 rounded-full bg-gray-600" />
    </div>
  );
}

function AnimatedDots() {
  return (
    <span className="inline-flex gap-[2px] ml-1">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          animate={{ opacity: [0.2, 1, 0.2] }}
          transition={{ duration: 1.2, repeat: Infinity, delay: i * 0.2 }}
          className="w-[3px] h-[3px] rounded-full bg-current inline-block"
        />
      ))}
    </span>
  );
}

interface Props {
  steps: ActivityStep[];
}

export default function AIActivityPanel({ steps }: Props) {
  return (
    <div className="rounded-2xl border border-white/[0.06] bg-[#0a0f1a]/80 backdrop-blur-md p-5">
      <div className="flex items-center gap-2 mb-4">
        <div className="w-2 h-2 rounded-full bg-indigo-500 animate-pulse" />
        <span className="text-[11px] font-bold uppercase tracking-[0.16em] text-indigo-400">
          AI Engine Activity
        </span>
      </div>

      <div className="space-y-1">
        <AnimatePresence initial={false}>
          {steps.map((step) => (
            <motion.div
              key={step.id}
              initial={{ opacity: 0, x: -12, height: 0 }}
              animate={{ opacity: 1, x: 0, height: "auto" }}
              exit={{ opacity: 0, x: 12, height: 0 }}
              transition={{ duration: 0.25 }}
              className="flex items-center gap-3 py-2 px-2 rounded-lg hover:bg-white/[0.02] transition-colors"
            >
              <StatusIcon status={step.status} />
              <span
                className={`text-sm transition-colors ${
                  step.status === "active"
                    ? "text-gray-200"
                    : step.status === "done"
                    ? "text-gray-400"
                    : "text-gray-600"
                }`}
              >
                {step.text}
                {step.status === "active" && <AnimatedDots />}
              </span>
              {step.detail && (
                <span className="ml-auto text-[11px] text-gray-500 font-mono">
                  {step.detail}
                </span>
              )}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
