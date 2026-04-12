"use client";

import { motion } from "framer-motion";

export default function SuccessPanel() {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.85, y: 20 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      transition={{
        type: "spring",
        stiffness: 300,
        damping: 20,
        delay: 0.1,
      }}
      className="rounded-2xl border border-emerald-500/20 bg-gradient-to-b from-emerald-500/10 to-emerald-500/[0.03] p-8 text-center"
    >
      {/* Checkmark */}
      <motion.div
        initial={{ scale: 0 }}
        animate={{ scale: 1 }}
        transition={{
          type: "spring",
          stiffness: 400,
          damping: 15,
          delay: 0.3,
        }}
        className="w-16 h-16 mx-auto mb-5 rounded-full bg-emerald-500/15 flex items-center justify-center"
      >
        <motion.svg
          width="32"
          height="32"
          viewBox="0 0 32 32"
          fill="none"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 0.5, delay: 0.5 }}
        >
          <motion.path
            d="M8 16L14 22L24 10"
            stroke="#22C55E"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          />
        </motion.svg>
      </motion.div>

      <motion.h3
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.6 }}
        className="text-xl font-bold text-gray-100 mb-2"
      >
        Automation Completed
      </motion.h3>
      <motion.p
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.75 }}
        className="text-sm text-gray-400"
      >
        All fields detected, validated, and submitted successfully.
      </motion.p>

      {/* Stats */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.9 }}
        className="mt-6 grid grid-cols-3 gap-3"
      >
        {[
          { label: "Fields", value: "3/3" },
          { label: "Accuracy", value: "98%" },
          { label: "Duration", value: "4.2s" },
        ].map((stat) => (
          <div
            key={stat.label}
            className="py-2.5 px-3 rounded-xl bg-white/[0.03] border border-white/[0.05]"
          >
            <span className="text-[11px] text-gray-500 block">{stat.label}</span>
            <span className="text-base font-bold text-gray-200">
              {stat.value}
            </span>
          </div>
        ))}
      </motion.div>
    </motion.div>
  );
}
