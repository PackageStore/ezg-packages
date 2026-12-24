---
description: Prioritize FigCraft Live Collab for parallel UI workers (host owns save/prune/commit; workers join live on disjoint pages/frames).
---

# FigCraft Live Collab — parallel UI default

Prioritize Live Collab for parallel `.figcraft` workers (`ezg-figcraft-bridge` § Many sessions):

- **Host:** `FigCraft --control <ctrl> "<file>"` (no `--automation-*-root`), `collab.host {bind: "local", port: <ws>}`, disjoint pages/frames.
- **Workers:** headless MCP (`--automation-allow-server ws://127.0.0.1:<ws>/`), `collab.join`; no worktree `save_file`, cross-peer `undo`, or `file.saveVersion`. Coordinator saves, prunes `<100MB`, commits, re-hosts after reload.

Owner (2026-12-23): "thế thì mày hợp tác với agy coordi để lưu cách làm figcraft đó vào user level ui và figcraft đi, tao và team tao khi làm figcraft luôn chạy song song nhiều worker, nên ưu tiên việc live collab"
