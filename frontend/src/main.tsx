import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ApiError } from "./api/client";
import { App } from "./App";
import { AuthProvider } from "./auth/AuthContext";
import "./styles/app.css";

// Die interne Anwendung liegt unter /app, das öffentliche Portal unter /karriere (eigener Einstieg portal.html).
if (!window.location.pathname.startsWith("/app")) window.history.replaceState(null, "", "/app/");

const stored = localStorage.getItem("vr-theme");
document.documentElement.dataset.theme =
  stored ?? (window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light");

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (n, err) => !(err instanceof ApiError && err.status < 500) && n < 2,
      refetchOnWindowFocus: false,
      staleTime: 10_000,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter basename="/app">
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
