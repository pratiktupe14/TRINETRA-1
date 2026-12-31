# Frontend Asset Packaging

- Production React/Vite `dist/` bundled inside `_internal/dist/`.
- Static UI server serves SPA fallback (`index.html`) + dynamic `/__desktop_config.json` (`api_base`, `ws_base`, `desktop_architecture`, `safe_mode`, zero auth token exposed).
- Zero dependency on `localhost:5173` or Vite dev server at runtime.
