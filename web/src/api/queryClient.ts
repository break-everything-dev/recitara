import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "./client";

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 15_000,
        // An answer is an answer; and a missing server has its own banner and retry.
        retry: false,
        refetchOnWindowFocus: true,
      },
      mutations: { retry: false },
    },
  });
}

export const isMissing = (error: unknown): boolean =>
  error instanceof ApiError && error.status === 404;
