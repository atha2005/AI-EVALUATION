"use client";

import { useEffect, useRef, useState } from "react";

import { apiClient, type RunProgress } from "@/lib/api";
import { DEMO_MODE, normalizeRunStatus } from "@/lib/demo-mode";

type ConnectionState =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "error";

type UseRunProgressResult = {
  connectionState: ConnectionState;
  progress: RunProgress | null;
  retryCount: number;
};

type ProgressPayload = {
  eta_seconds?: number | null;
  latest_result_summary?: string | null;
  percent?: number | null;
  run_id: string;
  status?: string | null;
  type?: string;
};

function buildWebSocketUrl(runId: string, orgId: string) {
  const baseUrl =
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    (typeof window !== "undefined" ? window.location.origin : "");
  const url = new URL(baseUrl || "http://localhost");

  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = `/api/v1/ws/runs/${runId}/progress`;
  url.searchParams.set("org_id", orgId);

  return url.toString();
}

export default function useRunProgress(
  runId?: string,
  orgId?: string,
): UseRunProgressResult {
  const [progress, setProgress] = useState<RunProgress | null>(null);
  const [connectionState, setConnectionState] = useState<ConnectionState>("idle");
  const [retryCount, setRetryCount] = useState(0);
  const retryTimeoutRef = useRef<number | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const isTerminalRef = useRef(false);

  useEffect(() => {
    if (!runId) {
      setProgress(null);
      setConnectionState("idle");
      setRetryCount(0);
      return;
    }

    let cancelled = false;
    const activeRunId = runId;
    const activeOrgId = orgId;
    isTerminalRef.current = false;

    async function pollProgress() {
      try {
        const snapshot = await apiClient.getRunProgress(activeRunId);
        if (!cancelled) {
          if (snapshot.status === "complete" || snapshot.status === "failed") {
            isTerminalRef.current = true;
          }
          setProgress(snapshot);
        }
      } catch {
        if (!cancelled) {
          setConnectionState("error");
        }
      }
    }

    if (DEMO_MODE || !activeOrgId) {
      setConnectionState("connected");
      void pollProgress();
      const pollId = window.setInterval(() => {
        if (!isTerminalRef.current) {
          void pollProgress();
        }
      }, 4000);

      return () => {
        cancelled = true;
        window.clearInterval(pollId);
      };
    }

    function connect() {
      setConnectionState((current) =>
        current === "idle" ? "connecting" : "reconnecting",
      );

      try {
        const socket = new WebSocket(buildWebSocketUrl(activeRunId, activeOrgId!));
        socketRef.current = socket;

        socket.addEventListener("open", () => {
          if (cancelled) {
            return;
          }

          setConnectionState("connected");
          setRetryCount(0);
        });

        socket.addEventListener("message", (event) => {
          const payload = JSON.parse(event.data) as ProgressPayload;
          if (payload.type === "ping" || cancelled) {
            return;
          }

          const snapshot: RunProgress = {
            current_step: payload.status ?? "processing",
            eta_seconds: payload.eta_seconds ?? null,
            message: payload.latest_result_summary ?? "Run update received.",
            progress: payload.percent ?? 0,
            run_id: payload.run_id,
            status: normalizeRunStatus(payload.status),
          };

          if (snapshot.status === "complete" || snapshot.status === "failed") {
            isTerminalRef.current = true;
          }

          setProgress(snapshot);
        });

        socket.addEventListener("close", () => {
          if (cancelled || isTerminalRef.current) {
            return;
          }

          setConnectionState("reconnecting");
          setRetryCount((current) => current + 1);
          retryTimeoutRef.current = window.setTimeout(connect, 1500);
          void pollProgress();
        });

        socket.addEventListener("error", () => {
          if (!cancelled) {
            setConnectionState("error");
            void pollProgress();
          }
        });
      } catch {
        setConnectionState("error");
        void pollProgress();
      }
    }

    void pollProgress();
    connect();
    const pollId = window.setInterval(() => {
      if (socketRef.current?.readyState !== WebSocket.OPEN) {
        void pollProgress();
      }
    }, 5000);

    return () => {
      cancelled = true;
      window.clearInterval(pollId);
      if (retryTimeoutRef.current) {
        window.clearTimeout(retryTimeoutRef.current);
      }
      socketRef.current?.close();
    };
  }, [orgId, runId]);

  return {
    connectionState,
    progress,
    retryCount,
  };
}
