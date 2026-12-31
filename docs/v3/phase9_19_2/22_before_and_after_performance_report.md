# Before & After Performance Report

- `dist/assets/index-*.js` gzip: **`42.56 kB` → `43.90 kB` (`+1.34 kB` gzip)** for 15-domain unified nav + collapsible groups + search + recents + DEF-05 polling cleanup + tokens.
- Cold backend import on unplugged battery (`82%`): **`~146s`** (CPU-throttled Windows Defender + 675 routes; AC warm API p50 remains `13–59 ms`).
