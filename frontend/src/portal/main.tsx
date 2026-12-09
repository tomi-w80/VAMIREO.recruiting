import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ApiError } from "../api/client";
import "../styles/app.css";
import "../styles/portal.css";
import { PortalApp } from "./PortalApp";

// Das Portal folgt der Systemeinstellung für hell/dunkel; keine Speicherung im Browser.
document.documentElement.dataset.theme = window.matchMedia?.("(prefers-color-scheme: dark)").matches
  ? "dark"
  : "light";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (n, err) => !(err instanceof ApiError && err.status < 500) && n < 2,
      refetchOnWindowFocus: false,
      staleTime: 60_000,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter basename="/karriere">
        <PortalApp />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
