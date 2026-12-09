import { useCallback, useEffect, useState } from 'react';

export type Theme = 'light' | 'dark';

export const DARK_MODE_ENABLED: boolean = false;
const STORAGE_KEY = 'finbot.theme';

function storedTheme(): Theme | null {
  if (!DARK_MODE_ENABLED) return 'light';
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return value === 'light' || value === 'dark' ? value : null;
  } catch {
    return null;
  }
}

function systemTheme(): Theme {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export function applyInitialTheme(): void {
  document.documentElement.dataset.theme = storedTheme() ?? systemTheme();
}

export function useTheme(): { theme: Theme; toggle: () => void } {
  const [theme, setTheme] = useState<Theme>(() => storedTheme() ?? systemTheme());

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const toggle = useCallback(() => {
    setTheme((current) => {
      const next = current === 'dark' ? 'light' : 'dark';
      try {
        window.localStorage.setItem(STORAGE_KEY, next);
      } catch {
        // Private windows may refuse storage; the theme still changes for this visit.
      }
      return next;
    });
  }, []);

  return { theme, toggle };
}
