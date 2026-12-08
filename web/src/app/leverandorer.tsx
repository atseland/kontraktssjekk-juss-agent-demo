"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { useState } from "react";
import { Toaster } from "sonner";

export function Leverandorer({ children }: { children: React.ReactNode }) {
  const [klient] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } }),
  );
  return (
    <QueryClientProvider client={klient}>
      <MotionConfig reducedMotion="user">{children}</MotionConfig>
      <Toaster
        position="bottom-left"
        toastOptions={{
          style: {
            fontFamily: "var(--font-grotesk)",
            background: "var(--blekk)",
            color: "var(--papir)",
            border: "none",
            borderRadius: 8,
          },
        }}
      />
    </QueryClientProvider>
  );
}
