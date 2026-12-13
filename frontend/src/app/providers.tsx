import { QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { AuthProvider } from "./auth-context";
import { createQueryClient } from "./query-client";
import { ToastProvider } from "../components/feedback/ToastProvider";
import { ScrollMotionProvider } from "../components/motion/ScrollMotionProvider";

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(createQueryClient);
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <ScrollMotionProvider>{children}</ScrollMotionProvider>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
