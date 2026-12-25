import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

// Light / dark switch. The choice is kept in this browser (localStorage) and
// set as data-theme on <html>, where theme-dark.css picks it up.
const KEY = "sw-theme";
const listeners = new Set();

function readTheme() {
  try { return localStorage.getItem(KEY) === "dark" ? "dark" : "light"; } catch { return "light"; }
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#0b1220" : "#f3f6fb");
}

applyTheme(readTheme());

function setTheme(theme) {
  try { localStorage.setItem(KEY, theme); } catch { /* private window: the switch still works for this visit */ }
  applyTheme(theme);
  listeners.forEach((listener) => listener(theme));
}

function useTheme() {
  const [theme, setState] = useState(() => document.documentElement.dataset.theme || readTheme());
  useEffect(() => {
    listeners.add(setState);
    return () => listeners.delete(setState);
  }, []);
  return [theme, () => setTheme(theme === "dark" ? "light" : "dark")];
}

function ThemeSwitch({ compact = false }) {
  const [theme, toggle] = useTheme();
  const dark = theme === "dark";
  return (
    <button type="button" className={`theme-switch ${compact ? "compact" : ""}`} role="switch" aria-checked={dark} onClick={toggle}
      aria-label="Dark mode" title={dark ? "Switch to light mode" : "Switch to dark mode"}>
      <span className="ts-track" aria-hidden="true"><span className="ts-thumb">{dark ? <Moon size={12} /> : <Sun size={12} />}</span></span>
      {!compact && <span className="ts-label">{dark ? "Dark mode" : "Light mode"}</span>}
    </button>
  );
}

export { ThemeSwitch, useTheme };
