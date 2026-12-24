# Install FigCraft App & `figcraft-cli` (macOS / Windows / Linux)

**Never ask the user where to download FigCraft or `figcraft-cli`.** FigCraft is free and open-source (MIT / Apache-2.0):

- **Direct downloads (GitHub Releases — latest stable):** `https://github.com/storytold/figcraft/releases/latest`
- **All releases (including nightlies & `SHA256SUMS.txt`):** `https://github.com/storytold/figcraft/releases`
- **Website:** `https://getartcraft.com/apps/figcraft`
- **Source repo:** `https://github.com/storytold/figcraft`

When `FigCraft` or `figcraft-cli` is missing on a machine, install it directly using the commands below, verify `figcraft-cli --version`, and register the MCP server.

---

## 1. Check what is already installed

```bash
# macOS / Linux
which figcraft-cli || ls -l ~/.local/bin/figcraft-cli
ls -d /Applications/FigCraft.app 2>/dev/null || true
figcraft-cli --version 2>/dev/null || true
```

```powershell
# Windows (PowerShell)
Get-Command figcraft-cli -ErrorAction SilentlyContinue
Get-Command figcraft -ErrorAction SilentlyContinue
```

---

## 2. Install latest stable release

### macOS (Apple Silicon & Intel — universal)

Official release assets on `storytold/figcraft`:
- Desktop app: `figcraft-<ver>-macos-universal.dmg` → `/Applications/FigCraft.app`
- CLI: `figcraft-cli-<ver>-macos-universal.zip` → `~/.local/share/figcraft-cli/` + symlink `~/.local/bin/figcraft-cli`
- Checksums: `SHA256SUMS.txt`

One-shot install script (verifies SHA256, installs both app and CLI, cleans temp files):

```bash
set -euo pipefail
TAG=$(curl -fsSL https://api.github.com/repos/storytold/figcraft/releases/latest | python3 -c "import json,sys; print(json.load(sys.stdin)['tag_name'])")
VER="${TAG#v}"
BASE="https://github.com/storytold/figcraft/releases/download/${TAG}"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

DMG="figcraft-${VER}-macos-universal.dmg"
ZIP="figcraft-cli-${VER}-macos-universal.zip"

curl -fsSL -o "$TMP/SHA256SUMS.txt" "${BASE}/SHA256SUMS.txt"
curl -fsSL -o "$TMP/$DMG" "${BASE}/${DMG}"
curl -fsSL -o "$TMP/$ZIP" "${BASE}/${ZIP}"

(cd "$TMP" && grep -E "  (${DMG}|${ZIP})$" SHA256SUMS.txt | shasum -a 256 -c -)

# Install Desktop App -> /Applications/FigCraft.app
MNT=$(hdiutil attach -nobrowse "$TMP/$DMG" | awk '/\/Volumes\//{for(i=3;i<=NF;i++) printf "%s%s",$i,(i<NF?" ":""); print ""}')
rm -rf /Applications/FigCraft.app
cp -R "$MNT/FigCraft.app" /Applications/FigCraft.app
hdiutil detach "$MNT" -quiet

# Install CLI -> ~/.local/share/figcraft-cli/ + ~/.local/bin/figcraft-cli
rm -rf ~/.local/share/figcraft-cli
mkdir -p ~/.local/share/figcraft-cli ~/.local/bin
unzip -q "$TMP/$ZIP" -d ~/.local/share/figcraft-cli
CLI_BIN=$(find ~/.local/share/figcraft-cli -type f -name figcraft-cli | head -n 1)
chmod +x "$CLI_BIN"
ln -sf "$CLI_BIN" ~/.local/bin/figcraft-cli

~/.local/bin/figcraft-cli --version
```

> Make sure `~/.local/bin` is on `PATH` (`export PATH="$HOME/.local/bin:$PATH"` in `~/.zshrc`).
> CLI-only alternative via Homebrew: `brew install figcraft-cli`.

---

### Windows (x64 / arm64 / x86)

Official release assets on `storytold/figcraft` bundle **both** `figcraft.exe` and `figcraft-cli.exe`:
- Installer: `figcraft-<ver>-windows-x64.msi` (or `arm64` / `x86`)
- Portable (no admin needed): `figcraft-<ver>-windows-x64-portable.zip`

One-shot PowerShell portable install (no admin required, adds `%LOCALAPPDATA%\FigCraft` to user `PATH`):

```powershell
$ErrorActionPreference = "Stop"
$rel = Invoke-RestMethod "https://api.github.com/repos/storytold/figcraft/releases/latest"
$ver = $rel.tag_name.TrimStart("v")
$arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } else { "x64" }
$zipName = "figcraft-$ver-windows-$arch-portable.zip"
$asset = $rel.assets | Where-Object { $_.name -eq $zipName } | Select-Object -First 1
if (-not $asset) { throw "Asset $zipName not found in $($rel.tag_name)" }

$tmp = Join-Path $env:TEMP "figcraft-install"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$zipPath = Join-Path $tmp $zipName
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $zipPath

$dest = Join-Path $env:LOCALAPPDATA "FigCraft"
if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
Expand-Archive -Path $zipPath -DestinationPath $dest -Force
Remove-Item -Recurse -Force $tmp

# Locate folder containing figcraft-cli.exe (zip may have a top-level folder)
$cliDir = (Get-ChildItem -Path $dest -Filter "figcraft-cli.exe" -Recurse | Select-Object -First 1).DirectoryName
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$cliDir*") {
    [Environment]::SetEnvironmentVariable("Path", "$userPath;$cliDir", "User")
    $env:Path = "$env:Path;$cliDir"
}

& (Join-Path $cliDir "figcraft-cli.exe") --version
```

> Prefer the MSI installer? Download `figcraft-<ver>-windows-x64.msi` from `https://github.com/storytold/figcraft/releases/latest` and run `msiexec /i figcraft-<ver>-windows-x64.msi`.

---

### Linux (x86_64 / aarch64)

Download from `https://github.com/storytold/figcraft/releases/latest`:
- `figcraft-<ver>-linux-<arch>.AppImage` (also runs the bundled CLI via `./FigCraft.AppImage cli <args>`)
- Or `.deb` / `.rpm` / `.tar.gz` / `.flatpak` (all bundle `figcraft-cli`).

---

### Fallback: build CLI from source (Rust 1.95+)

```bash
git clone https://github.com/storytold/figcraft
cd figcraft
cargo build --release -p figcraft-cli
# binary: target/release/figcraft-cli
```

---

## 3. Register MCP & verify

After `figcraft-cli --version` succeeds:

### Option A — Attached to live FigCraft app (recommended for single-session or Live Collab host)

1. Register user-level MCP in Claude Code:
   ```bash
   claude mcp add figcraft-app -s user -- figcraft-cli mcp --attach 7980
   ```
2. Start the FigCraft app with its control channel enabled (never pass `--automation-*-root` if hosting Live Collab):
   - **macOS:** `/Applications/FigCraft.app/Contents/MacOS/FigCraft --control 7980 [path/to/file.figcraft]`
   - **Windows:** `figcraft.exe --control 7980 [path\to\file.figcraft]`
3. Reconnect `/mcp` (or restart the CLI session) so `mcp__figcraft-app__*` loads.

### Option B — Headless MCP (or Live Collab worker) in project `.mcp.json`

```json
{
  "mcpServers": {
    "figcraft": {
      "command": "figcraft-cli",
      "args": ["mcp", "--headless", "--automation-read-root", ".", "--automation-write-root", "."]
    }
  }
}
```

For a Live Collab worker, append `"--automation-allow-server", "ws://127.0.0.1:<collab-port>/"` (see `ezg-figcraft-bridge` § Many sessions).

### Smoke test

```bash
figcraft-cli --version
figcraft-cli commands --filter doc
```
