import { create } from "zustand";
import { persist } from "zustand/middleware";

type Theme = "light" | "dark";

const systemTheme = (): Theme =>
  window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";

export const applyTheme = (t: Theme) => document.documentElement.classList.toggle("dark", t === "dark");

export const useTheme = create<{ theme: Theme; toggle: () => void }>()(
  persist(
    (set, get) => ({
      theme: systemTheme(),
      toggle: () => {
        const theme = get().theme === "dark" ? "light" : "dark";
        applyTheme(theme);
        set({ theme });
      },
    }),
    { name: "msi-theme", onRehydrateStorage: () => (s) => s && applyTheme(s.theme) },
  ),
);
