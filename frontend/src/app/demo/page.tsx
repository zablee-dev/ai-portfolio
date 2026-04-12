"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import FloatingInput from "@/components/demo/FloatingInput";
import AIActivityPanel, {
  type ActivityStep,
} from "@/components/demo/AIActivityPanel";
import AutomationCursor from "@/components/demo/AutomationCursor";
import SuccessPanel from "@/components/demo/SuccessPanel";

/* ── Automation Script ────────────────────────────────────────────── */

interface FormState {
  name: string;
  email: string;
  city: string;
}

interface FieldMeta {
  key: keyof FormState;
  label: string;
  value: string;
}

const DEMO_DATA: FieldMeta[] = [
  { key: "name", label: "Full Name", value: "Alice Nguyen" },
  { key: "email", label: "Email Address", value: "alice@example.com" },
  { key: "city", label: "City", value: "Ho Chi Minh City" },
];

type Phase =
  | "idle"
  | "starting"
  | "detecting"
  | "typing"
  | "verifying"
  | "submitting"
  | "done";

/* ── Helpers ──────────────────────────────────────────────────────── */

function sleep(ms: number) {
  return new Promise((r) => setTimeout(r, ms));
}

function getElementCenter(id: string): { x: number; y: number } | null {
  const el = document.getElementById(id);
  if (!el) return null;
  const rect = el.getBoundingClientRect();
  return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
}

/* ── Page ─────────────────────────────────────────────────────────── */

export default function DemoPage() {
  const [mounted, setMounted] = useState(false);
  const [form, setForm] = useState<FormState>({
    name: "",
    email: "",
    city: "",
  });
  const [verified, setVerified] = useState<Record<string, boolean>>({});
  const [activeField, setActiveField] = useState<string | null>(null);
  const [highlightField, setHighlightField] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [steps, setSteps] = useState<ActivityStep[]>([]);
  const [cursor, setCursor] = useState({ x: -100, y: -100, visible: false, clicking: false });
  const runningRef = useRef(false);

  useEffect(() => { setMounted(true); }, []);

  if (!mounted) {
    return (
      <div className="min-h-screen bg-[#0B0F19] flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-indigo-500/30 border-t-indigo-500 rounded-full animate-spin" />
      </div>
    );
  }

  const updateStep = useCallback(
    (id: string, text: string, status: ActivityStep["status"], detail?: string) => {
      setSteps((prev) => {
        const existing = prev.findIndex((s) => s.id === id);
        const step: ActivityStep = { id, text, status, detail };
        if (existing >= 0) {
          const copy = [...prev];
          copy[existing] = step;
          return copy;
        }
        return [...prev, step];
      });
    },
    []
  );

  const moveCursorTo = useCallback(
    async (targetId: string, duration = 600) => {
      const pos = getElementCenter(targetId);
      if (!pos) return;
      setCursor((c) => ({ ...c, x: pos.x, y: pos.y, visible: true }));
      await sleep(duration);
    },
    []
  );

  const clickAt = useCallback(async () => {
    setCursor((c) => ({ ...c, clicking: true }));
    await sleep(150);
    setCursor((c) => ({ ...c, clicking: false }));
    await sleep(100);
  }, []);

  const typeText = useCallback(
    async (fieldKey: keyof FormState, text: string) => {
      for (let i = 0; i <= text.length; i++) {
        const partial = text.slice(0, i);
        setForm((f) => ({ ...f, [fieldKey]: partial }));
        await sleep(45 + Math.random() * 35);
      }
    },
    []
  );

  /* ── Run Automation ─────────────────────────────────────────────── */

  const runAutomation = useCallback(async () => {
    if (runningRef.current) return;
    runningRef.current = true;

    // Reset
    setForm({ name: "", email: "", city: "" });
    setVerified({});
    setActiveField(null);
    setHighlightField(null);
    setSteps([]);
    setPhase("starting");

    // Init cursor at center
    setCursor({ x: window.innerWidth / 2, y: window.innerHeight / 2, visible: true, clicking: false });
    await sleep(400);

    updateStep("init", "Initializing vision engine", "active");
    await sleep(800);
    updateStep("init", "Vision engine ready", "done", "OpenCV + AI");

    updateStep("scan", "Scanning page for form elements", "active");
    await sleep(600);
    updateStep("scan", "3 form fields detected", "done", "conf: 94%");

    // Process each field
    for (let i = 0; i < DEMO_DATA.length; i++) {
      const field = DEMO_DATA[i];
      const fieldId = `field-${field.key}`;
      const inputId = field.key;

      // 1. Detect
      setPhase("detecting");
      updateStep(`detect-${field.key}`, `Detecting "${field.label}" field`, "active");
      setHighlightField(field.key);
      await sleep(500);

      // Move cursor to field
      await moveCursorTo(fieldId, 500);
      updateStep(
        `detect-${field.key}`,
        `"${field.label}" field located`,
        "done",
        "template: 96%"
      );
      setHighlightField(null);

      // 2. Click
      await clickAt();
      setActiveField(field.key);
      await sleep(200);

      // 3. Type
      setPhase("typing");
      updateStep(`type-${field.key}`, `Typing into ${field.label}`, "active");
      await typeText(field.key, field.value);
      updateStep(
        `type-${field.key}`,
        `Typed "${field.value}"`,
        "done",
        `${field.value.length} chars`
      );

      // 4. Verify
      setPhase("verifying");
      updateStep(`verify-${field.key}`, `Verifying ${field.label}`, "active");
      await sleep(400);
      setVerified((v) => ({ ...v, [field.key]: true }));
      updateStep(
        `verify-${field.key}`,
        `${field.label} verified`,
        "done",
        "OCR match ✓"
      );
      setActiveField(null);
      await sleep(200);
    }

    // Submit
    setPhase("submitting");
    updateStep("submit", "Locating submit button", "active");
    await moveCursorTo("submit-btn", 500);
    await sleep(300);
    updateStep("submit", "Clicking submit", "active");
    await clickAt();
    await sleep(600);
    updateStep("submit", "Form submitted", "done", "200 OK");

    // Verify submission
    updateStep("verify-submit", "Verifying submission result", "active");
    await sleep(500);
    updateStep("verify-submit", "Submission confirmed", "done", "state: success");

    // Done
    setPhase("done");
    setCursor((c) => ({ ...c, visible: false }));
    runningRef.current = false;
  }, [updateStep, moveCursorTo, clickAt, typeText]);

  return (
    <div className="min-h-screen bg-[#0B0F19] text-gray-200 flex items-center justify-center p-6">
      {/* Background gradient */}
      <div className="fixed inset-0 pointer-events-none">
        <div className="absolute top-0 left-1/3 w-[600px] h-[600px] rounded-full bg-indigo-600/[0.07] blur-[120px]" />
        <div className="absolute bottom-0 right-1/4 w-[500px] h-[500px] rounded-full bg-cyan-500/[0.05] blur-[100px]" />
      </div>

      {/* Cursor */}
      <AutomationCursor {...cursor} />

      {/* Main card */}
      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="relative w-full max-w-[600px] z-10"
      >
        {/* Card glow */}
        <div className="absolute -inset-[1px] rounded-3xl bg-gradient-to-b from-white/[0.08] to-white/[0.02] pointer-events-none" />

        <div className="relative rounded-3xl bg-[#111827]/90 backdrop-blur-xl border border-white/[0.06] shadow-[0_32px_80px_rgba(0,0,0,0.5)] overflow-hidden">
          {/* Header */}
          <div className="px-8 pt-8 pb-5">
            <div className="flex items-center gap-3 mb-1">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center text-sm font-bold text-white">
                V
              </div>
              <div>
                <h1 className="text-xl font-bold text-gray-100">
                  Vision AI Form
                </h1>
                <p className="text-[13px] text-gray-500">
                  AI-powered automation demo
                </p>
              </div>
              <div className="ml-auto">
                <span
                  className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                    phase === "idle"
                      ? "bg-white/5 text-gray-500"
                      : phase === "done"
                      ? "bg-emerald-500/15 text-emerald-400"
                      : "bg-indigo-500/15 text-indigo-400"
                  }`}
                >
                  {(phase !== "idle" && phase !== "done") && (
                    <span className="w-1.5 h-1.5 rounded-full bg-current animate-pulse" />
                  )}
                  {phase}
                </span>
              </div>
            </div>
          </div>

          {/* Divider */}
          <div className="h-[1px] bg-gradient-to-r from-transparent via-white/[0.06] to-transparent" />

          {/* Content */}
          <div className="px-8 py-6 space-y-4">
            <AnimatePresence mode="wait">
              {phase !== "done" ? (
                <motion.div
                  key="form"
                  exit={{ opacity: 0, y: -12 }}
                  className="space-y-4"
                >
                  {/* Input fields */}
                  {DEMO_DATA.map((field) => (
                    <FloatingInput
                      key={field.key}
                      id={field.key}
                      label={field.label}
                      value={form[field.key]}
                      onChange={(v) =>
                        setForm((f) => ({ ...f, [field.key]: v }))
                      }
                      verified={verified[field.key]}
                      focused={activeField === field.key}
                      highlight={highlightField === field.key}
                    />
                  ))}

                  {/* Submit button */}
                  <motion.button
                    id="submit-btn"
                    whileHover={{ scale: phase === "idle" ? 1.02 : 1 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={runAutomation}
                    disabled={phase !== "idle"}
                    className={`w-full py-3.5 rounded-2xl font-bold text-sm transition-all duration-300 ${
                      phase === "idle"
                        ? "bg-gradient-to-r from-indigo-600 to-cyan-600 text-white shadow-[0_8px_32px_rgba(99,102,241,0.3)] hover:shadow-[0_12px_40px_rgba(99,102,241,0.4)]"
                        : "bg-gradient-to-r from-indigo-600/40 to-cyan-600/40 text-white/50 cursor-default"
                    }`}
                  >
                    {phase === "idle" ? (
                      <span className="flex items-center justify-center gap-2">
                        Run Automation
                        <svg
                          width="16"
                          height="16"
                          viewBox="0 0 16 16"
                          fill="none"
                        >
                          <path
                            d="M3 8H13M13 8L9 4M13 8L9 12"
                            stroke="currentColor"
                            strokeWidth="1.5"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>
                      </span>
                    ) : (
                      <span className="flex items-center justify-center gap-2">
                        <span className="w-4 h-4 border-2 border-white/30 border-t-white/80 rounded-full animate-spin" />
                        Processing…
                      </span>
                    )}
                  </motion.button>
                </motion.div>
              ) : (
                <motion.div
                  key="success"
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                >
                  <SuccessPanel />

                  {/* Run again */}
                  <motion.button
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ delay: 1.2 }}
                    onClick={() => {
                      setPhase("idle");
                      setForm({ name: "", email: "", city: "" });
                      setVerified({});
                      setSteps([]);
                    }}
                    className="w-full mt-4 py-3 rounded-2xl text-sm font-semibold bg-white/[0.05] hover:bg-white/[0.08] border border-white/[0.06] transition-colors"
                  >
                    Run Again
                  </motion.button>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* AI Activity Panel */}
          <AnimatePresence>
            {steps.length > 0 && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: "auto", opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                className="px-8 pb-6 overflow-hidden"
              >
                <AIActivityPanel steps={steps} />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Footer */}
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.8 }}
          className="text-center text-[11px] text-gray-600 mt-5"
        >
          Vision RPA • AI Automation Platform • Pure Computer Vision
        </motion.p>
      </motion.div>
    </div>
  );
}
