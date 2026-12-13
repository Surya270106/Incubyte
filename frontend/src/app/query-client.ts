import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "../lib/api/errors";

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 20_000,
        refetchOnWindowFocus: true,
        retry: (failureCount, error) => {
          if (error instanceof ApiError) {
            if ([401, 403, 404, 409, 422].includes(error.status)) return false;
            return (
              failureCount < 1 && (error.status === 0 || error.status >= 500)
            );
          }
          return failureCount < 1;
        },
      },
      mutations: {
        retry: false,
      },
    },
  });
}
