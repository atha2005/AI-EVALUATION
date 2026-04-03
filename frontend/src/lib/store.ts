import { create } from "zustand";

import type { RunDetail, RunListItem, RunProgress } from "@/lib/api";

export type RunFilters = {
  search: string;
  status: string;
};

export type RunListState = {
  items: RunListItem[];
  isLoading: boolean;
  error: string | null;
};

export type RunDetailState = {
  item: RunDetail | null;
  isLoading: boolean;
  error: string | null;
};

export type RunProgressState = {
  item: RunProgress | null;
  isLoading: boolean;
  error: string | null;
};

type AppStore = {
  activeOrgId: string | null;
  selectedRunId: string | null;
  runFilters: RunFilters;
  runList: RunListState;
  runDetail: RunDetailState;
  runProgress: RunProgressState;
  setActiveOrgId: (orgId: string | null) => void;
  setSelectedRunId: (runId: string | null) => void;
  setRunFilters: (filters: Partial<RunFilters>) => void;
  setRunList: (state: Partial<RunListState>) => void;
  setRunDetail: (state: Partial<RunDetailState>) => void;
  setRunProgress: (state: Partial<RunProgressState>) => void;
};

export const useAppStore = create<AppStore>((set) => ({
  activeOrgId: null,
  selectedRunId: null,
  runFilters: {
    search: "",
    status: "all",
  },
  runList: {
    items: [],
    isLoading: false,
    error: null,
  },
  runDetail: {
    item: null,
    isLoading: false,
    error: null,
  },
  runProgress: {
    item: null,
    isLoading: false,
    error: null,
  },
  setActiveOrgId: (activeOrgId) => set({ activeOrgId }),
  setSelectedRunId: (selectedRunId) => set({ selectedRunId }),
  setRunFilters: (filters) =>
    set((state) => ({
      runFilters: {
        ...state.runFilters,
        ...filters,
      },
    })),
  setRunList: (runList) =>
    set((state) => ({
      runList: {
        ...state.runList,
        ...runList,
      },
    })),
  setRunDetail: (runDetail) =>
    set((state) => ({
      runDetail: {
        ...state.runDetail,
        ...runDetail,
      },
    })),
  setRunProgress: (runProgress) =>
    set((state) => ({
      runProgress: {
        ...state.runProgress,
        ...runProgress,
      },
    })),
}));
