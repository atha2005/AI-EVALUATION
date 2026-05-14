export const DEMO_MODE = process.env.NEXT_PUBLIC_DEMO_MODE !== "false";

export const DEMO_ORG_ID = "demo-org";

export function normalizeRunStatus(value: string | null | undefined) {
  const normalized = (value ?? "queued").toLowerCase();

  switch (normalized) {
    case "pending":
    case "queued":
    case "generating_tests":
    case "executing":
    case "evaluating":
    case "aggregating":
    case "complete":
    case "failed":
    case "running":
      return normalized === "running" ? "executing" : normalized;
    default:
      return "queued";
  }
}

export function percentage(value: unknown) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return null;
  }

  return value <= 1 ? value * 100 : value;
}

export function providerFromModelName(modelName: string) {
  if (modelName.includes("/")) {
    return modelName.split("/")[0] || null;
  }

  return null;
}
