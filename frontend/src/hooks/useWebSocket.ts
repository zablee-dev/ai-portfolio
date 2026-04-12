/** WebSocket hook — connects to backend and dispatches events to stores */

"use client";

import { useEffect, useRef } from "react";
import { WS_URL, type AutomationEvent } from "@/lib/types";
import { useAutomationStore, useEventStore } from "@/stores/stores";

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const setMetrics = useAutomationStore((s) => s.setMetrics);
  const setStepLabel = useAutomationStore((s) => s.setStepLabel);
  const setConnected = useAutomationStore((s) => s.setConnected);
  const addEvent = useEventStore((s) => s.addEvent);

  useEffect(() => {
    let reconnectTimer: ReturnType<typeof setTimeout>;

    function connect() {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.addEventListener("open", () => {
        setConnected(true);
        ws.send("ready");
      });

      ws.addEventListener("message", ({ data }) => {
        try {
          const event: AutomationEvent = JSON.parse(data);
          addEvent(event);

          // Update metrics
          if (event.event_type === "metrics_update" || event.event_type === "metrics") {
            setMetrics(event.payload as Record<string, unknown> as any);
          }

          // Update step label
          if (event.event_type === "step_started") {
            setStepLabel(String(event.payload.step_id || ""));
          }

          ws.send("ack");
        } catch {
          // ignore parse errors
        }
      });

      ws.addEventListener("close", () => {
        setConnected(false);
        reconnectTimer = setTimeout(connect, 2000);
      });

      ws.addEventListener("error", () => {
        ws.close();
      });
    }

    connect();

    return () => {
      clearTimeout(reconnectTimer);
      wsRef.current?.close();
    };
  }, [setMetrics, setStepLabel, setConnected, addEvent]);
}
