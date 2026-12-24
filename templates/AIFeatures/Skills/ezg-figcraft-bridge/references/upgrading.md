# Keep FigCraft current

FigCraft is new and ships often; run the newest stable release (owner rule, 2026-11-29).

- Releases: GitHub `storytold/figcraft`: `figcraft-<v>-macos-universal.dmg` (app), `figcraft-cli-<v>-macos-universal.zip` (CLI, unpacked to `~/.local/share/figcraft-cli/`, symlinked as `~/.local/bin/figcraft-cli`), `SHA256SUMS.txt`; daily `-nightly.<date>` builds are pre-releases.
- At the start of a work day and before handing out a UI job: `gh api repos/storytold/figcraft/releases/latest --jq .tag_name` against `figcraft-cli --version`. A newer stable → update now, not after the job. A nightly only when it fixes a FigCraft bug that blocks the work; name it in the commit.
- Update: check the SHA256, replace app and CLI at the same version while no session runs `figcraft-cli`, delete the old app and CLI (keep no backup copy), then restart the sessions (each MCP server keeps the old process). Smoke test: `info` the design file, `render` one screen, import one screen; then refresh `references/` and the version lines of these skills.
- Owner, verbatim (2026-12-07): "xóa đi và xóa luôn đoạn bắt giữ bản cũ đi. đã có 1 tỉ cái versioning rồi giữ backup app figcraft làm gì"
