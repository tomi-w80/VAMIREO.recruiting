import { useEffect, useState } from "react";

type Theme = "light" | "dark";
const KEY = "vr-theme";

function initial(): Theme {
  const stored = localStorage.getItem(KEY);
  if (stored === "light" || stored === "dark") return stored;
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(initial);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(KEY, theme);
  }, [theme]);
  return (
    <button
      className="btn small"
      onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
      aria-label={theme === "dark" ? "Helles Design verwenden" : "Dunkles Design verwenden"}
    >
      {theme === "dark" ? "Helles Design" : "Dunkles Design"}
    </button>
  );
}
