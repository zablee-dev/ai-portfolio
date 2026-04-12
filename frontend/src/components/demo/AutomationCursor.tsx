"use client";

import { motion, AnimatePresence } from "framer-motion";
import { useState, useEffect } from "react";

interface CursorProps {
  x: number;
  y: number;
  visible: boolean;
  clicking: boolean;
}

export default function AutomationCursor({
  x,
  y,
  visible,
  clicking,
}: CursorProps) {
  const [trail, setTrail] = useState<{ x: number; y: number; id: number }[]>([]);
  const [clickRipples, setClickRipples] = useState<
    { x: number; y: number; id: number }[]
  >([]);

  // Trail effect
  useEffect(() => {
    if (!visible) return;
    const id = Date.now();
    setTrail((prev) => [...prev.slice(-8), { x, y, id }]);
  }, [x, y, visible]);

  // Click ripple
  useEffect(() => {
    if (clicking) {
      const id = Date.now();
      setClickRipples((prev) => [...prev, { x, y, id }]);
      setTimeout(() => {
        setClickRipples((prev) => prev.filter((r) => r.id !== id));
      }, 600);
    }
  }, [clicking, x, y]);

  if (!visible) return null;

  return (
    <div className="fixed inset-0 pointer-events-none z-[9999]">
      {/* Trail dots */}
      {trail.map((dot, i) => (
        <motion.div
          key={dot.id}
          initial={{ opacity: 0.5, scale: 1 }}
          animate={{ opacity: 0, scale: 0.3 }}
          transition={{ duration: 0.6 }}
          className="absolute w-2 h-2 rounded-full bg-indigo-400/50"
          style={{ left: dot.x - 4, top: dot.y - 4 }}
        />
      ))}

      {/* Click ripples */}
      <AnimatePresence>
        {clickRipples.map((ripple) => (
          <motion.div
            key={ripple.id}
            initial={{ scale: 0, opacity: 0.7 }}
            animate={{ scale: 3, opacity: 0 }}
            exit={{}}
            transition={{ duration: 0.5, ease: "easeOut" }}
            className="absolute w-8 h-8 rounded-full border-2 border-cyan-400/60"
            style={{ left: ripple.x - 16, top: ripple.y - 16 }}
          />
        ))}
      </AnimatePresence>

      {/* Main cursor */}
      <motion.div
        animate={{ x: x - 6, y: y - 6 }}
        transition={{
          type: "spring",
          stiffness: 180,
          damping: 22,
          mass: 0.8,
        }}
        className="absolute"
      >
        {/* Glow */}
        <div className="absolute -inset-3 rounded-full bg-indigo-500/20 blur-md" />

        {/* Cursor body */}
        <motion.div
          animate={{ scale: clicking ? 0.7 : 1 }}
          transition={{ type: "spring", stiffness: 600, damping: 15 }}
          className="relative w-3 h-3 rounded-full bg-gradient-to-br from-indigo-400 to-cyan-400 shadow-[0_0_12px_rgba(99,102,241,0.5)]"
        />

        {/* Outer ring */}
        <motion.div
          animate={{
            scale: clicking ? 1.5 : 1,
            opacity: clicking ? 0 : 0.6,
          }}
          transition={{ duration: 0.3 }}
          className="absolute -inset-1.5 rounded-full border border-indigo-400/40"
        />
      </motion.div>
    </div>
  );
}
