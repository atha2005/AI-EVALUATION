"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { useAuth } from "@clerk/nextjs";
import { useEffect, useRef } from "react";

import { apiClient, setApiTokenGetter } from "@/lib/api";
import { getQueryClient } from "@/lib/query-client";

type ProvidersProps = {
  children: React.ReactNode;
};

export default function Providers({ children }: ProvidersProps) {
  const queryClient = getQueryClient();

  useEffect(() => {
    setApiTokenGetter(undefined);

    return () => {
      setApiTokenGetter(undefined);
    };
  }, []);

  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}

export function ClerkTokenBridge() {
  const { getToken, isLoaded, isSignedIn } = useAuth();
  const hasSyncedRef = useRef(false);

  useEffect(() => {
    setApiTokenGetter(async () => {
      if (!isLoaded || !isSignedIn) {
        return null;
      }

      return getToken();
    });

    return () => {
      setApiTokenGetter(undefined);
    };
  }, [getToken, isLoaded, isSignedIn]);

  useEffect(() => {
    if (!isLoaded || !isSignedIn || hasSyncedRef.current) {
      return;
    }

    hasSyncedRef.current = true;
    void apiClient.syncAuth().catch(() => undefined);
  }, [isLoaded, isSignedIn]);

  return null;
}
