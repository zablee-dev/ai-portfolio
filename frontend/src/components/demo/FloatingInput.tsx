"use client";

import { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";

interface FloatingInputProps {
  id: string;
  label: string;
  type?: string;
  value: string;
  onChange: (v: string) => void;
  verified?: boolean;
  focused?: boolean;
  highlight?: boolean;
}

export default function FloatingInput({
  id,
  label,
  type = "text",
  value,
  onChange,
  verified,
  focused: externalFocused,
  highlight,
}: FloatingInputProps) {
  const [internalFocused, setInternalFocused] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const isFocused = externalFocused ?? internalFocused;
  const isActive = isFocused || value.length > 0;

  useEffect(() => {
    if (externalFocused && inputRef.current) {
      inputRef.current.focus();
    }
  }, [externalFocused]);

  return (
    <div className="relative group" id={`field-${id}`}>
      {/* Glow effect on focus */}
      <AnimatePresence>
        {isFocused && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute -inset-[1px] rounded-2xl bg-gradient-to-r from-indigo-500/30 via-cyan-500/20 to-indigo-500/30 blur-sm"
          />
        )}
      </AnimatePresence>

      {/* Highlight shimmer */}
      <AnimatePresence>
        {highlight && (
          <motion.div
            initial={{ opacity: 0. }}
            animate={{ opacity: [0, 0.6, 0] }}
            transition={{ duration: 1.2, repeat: Infinity }}
            className="absolute -inset-[2px] rounded-2xl bg-gradient-to-r from-transparent via-cyan-400/25 to-transparent"
          />
        )}
      </AnimatePresence>

      <div
        className={`relative rounded-2xl border transition-all duration-300 ${
          isFocused
            ? "border-indigo-500/60 bg-[#0d1424] shadow-[0_0_24px_rgba(99,102,241,0.12)]"
            : "border-white/[0.08] bg-[#111827]/80 hover:border-white/[0.14]"
        }`}
      >
        {/* Floating label */}
        <motion.label
          htmlFor={id}
          className={`absolute left-4 transition-colors duration-200 pointer-events-none ${
            isActive
              ? "text-[11px] font-semibold tracking-wider uppercase"
              : "text-sm"
          } ${
            isFocused
              ? "text-indigo-400"
              : isActive
              ? "text-gray-400"
              : "text-gray-500"
          }`}
          animate={{
            top: isActive ? 10 : 20,
          }}
          transition={{ type: "spring", stiffness: 400, damping: 30 }}
        >
          {label}
        </motion.label>

        <input
          ref={inputRef}
          id={id}
          type={type}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onFocus={() => setInternalFocused(true)}
          onBlur={() => setInternalFocused(false)}
          className={`w-full bg-transparent px-4 pb-3 text-[15px] text-gray-100 focus:outline-none ${
            isActive ? "pt-7" : "pt-5"
          }`}
          autoComplete="off"
        />
      </div>

      {/* Verified badge */}
      <AnimatePresence>
        {verified && (
          <motion.div
            initial={{ opacity: 0, scale: 0.5, x: 10 }}
            animate={{ opacity: 1, scale: 1, x: 0 }}
            exit={{ opacity: 0, scale: 0.5 }}
            transition={{ type: "spring", stiffness: 500, damping: 25 }}
            className="absolute right-4 top-1/2 -translate-y-1/2 flex items-center gap-1.5"
          >
            <div className="w-5 h-5 rounded-full bg-emerald-500/20 flex items-center justify-center">
              <svg
                width="12"
                height="12"
                viewBox="0 0 12 12"
                fill="none"
                className="text-emerald-400"
              >
                <path
                  d="M2.5 6L5 8.5L9.5 3.5"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </div>
            <span className="text-[11px] text-emerald-400 font-medium">
              Verified
            </span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
