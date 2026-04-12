/** Live screen MJPEG view with detection overlays */
"use client";

import { STREAM_URL } from "@/lib/types";
import { useAutomationStore } from "@/stores/stores";

export default function LiveScreenView() {
  const detections = useAutomationStore((s) => s.detections);
  const cursorPos = useAutomationStore((s) => s.cursorPos);
  const stepLabel = useAutomationStore((s) => s.stepLabel);

  return (
    <div className="glass-panel p-3 relative">
      <div className="flex items-center gap-2 mb-2 px-1">
        <div className="w-2.5 h-2.5 rounded-full bg-danger" />
        <span className="text-xs font-semibold uppercase tracking-widest text-muted">
          Live View
        </span>
        {stepLabel && (
          <span className="ml-auto text-xs text-accent-soft bg-accent/10 px-2.5 py-0.5 rounded-full">
            {stepLabel}
          </span>
        )}
      </div>

      <div className="relative rounded-xl overflow-hidden bg-black/40 aspect-video">
        {/* MJPEG stream */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={STREAM_URL}
          alt="Live screen capture"
          className="w-full h-full object-contain"
          loading="eager"
        />

        {/* Detection overlays */}
        <svg className="absolute inset-0 w-full h-full pointer-events-none">
          {detections.map((d, i) => {
            const color =
              d.source === "ai"
                ? "#ff9f5a"
                : d.source === "ocr"
                ? "#60a5fa"
                : "#3dd9b4";
            return (
              <g key={i}>
                <rect
                  x={d.x}
                  y={d.y}
                  width={d.width}
                  height={d.height}
                  fill="none"
                  stroke={color}
                  strokeWidth={2}
                  rx={4}
                  opacity={0.85}
                />
                <text
                  x={d.x}
                  y={d.y - 4}
                  fill={color}
                  fontSize={11}
                  fontWeight={600}
                >
                  {d.label} {Math.round(d.confidence * 100)}%
                </text>
              </g>
            );
          })}

          {/* Cursor */}
          {cursorPos && (
            <>
              <circle
                cx={cursorPos[0]}
                cy={cursorPos[1]}
                r={6}
                fill="rgba(255,0,0,0.5)"
                stroke="#ff0000"
                strokeWidth={2}
              />
              <circle
                cx={cursorPos[0]}
                cy={cursorPos[1]}
                r={14}
                fill="none"
                stroke="rgba(255,0,0,0.25)"
                strokeWidth={1}
              />
            </>
          )}
        </svg>
      </div>
    </div>
  );
}
