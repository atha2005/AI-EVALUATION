import { QueryClient } from "@tanstack/react-query";

let browserQueryClient: QueryClient | undefined;

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        refetchOnWindowFocus: false,
        retry: 1,
      },
    },
  });
}

export function getQueryClient() {
  if (typeof window === "undefined") {
    return makeQueryClient();
  }

  browserQueryClient ??= makeQueryClient();
  return browserQueryClient;
}

export const queryKeys = {
  runs: ["runs"] as const,
  runDetail: (runId: string) => ["runs", runId] as const,
  runProgress: (runId: string) => ["runs", runId, "progress"] as const,
  models: ["models"] as const,
  leaderboard: ["leaderboard"] as const,
  report: (runId: string) => ["reports", runId] as const,
};
