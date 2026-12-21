import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ApiError } from "../api/client";
// Schriften der Website lokal ausgeliefert (SIL Open Font License, OE-51); kein Abruf aus dem Internet
import "@fontsource/roboto-condensed/latin-300.css";
import "@fontsource/roboto-condensed/latin-400.css";
import "@fontsource/roboto-condensed/latin-400-italic.css";
import "@fontsource/roboto-condensed/latin-700.css";
import "@fontsource/anton/latin-400.css";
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
