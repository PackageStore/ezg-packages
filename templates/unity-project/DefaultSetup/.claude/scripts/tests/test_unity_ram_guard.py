"""Tests for the Unity RAM guard, the OAuth refresh-race retry and the print-mode background wait.

- unity-ram-guard.sh: limit parsing (--config), measurement on a fake process table (`ps` stub first on
  PATH), every skip rule, the restart-unity --status interlock (it must list the measured Editor and nothing
  that is not exactly this project's), the reopen-binary check against the Unity Hub lookup restart-unity
  uses, exit codes of the restart paths (stub restart-unity; the real script only ever runs with --status /
  --dry-run, behind a guard that refuses the rest)
- unity-ram-guard.ps1: --Config parity with the bash twin, pure ASCII, and its restart flow on a fake CIM
- the loop: unity_ram_guard() exit code -> notify event, the same map in the PowerShell twin and campaign-simple,
  call order after pick, the INT/TERM trap
- notify.sh / notify.ps1: the UNITY_RAM_* events
- claude_failure_class / claude_failure_kind (+ Get-ClaudeFailureClass): "OAuth session expired" is
  auth_refresh, not auth; its retry path in both loops
- CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 for every agent session the loops spawn

No test kills or starts anything real. PowerShell tests skip without pwsh (set PWSH=<path to pwsh>).

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_unity_ram_guard.py" -v
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
CLAUDE = SCRIPTS.parent
GUARD_SH = SCRIPTS / "unity-ram-guard.sh"
GUARD_PS = SCRIPTS / "unity-ram-guard.ps1"
LOOP_SH = SCRIPTS / "run-backlog-loop.sh"
LOOP_PS = SCRIPTS / "run-backlog-loop-core.ps1"
RESTART_DIR = CLAUDE / "skills" / "restart-unity" / "scripts"
PWSH = os.environ.get("PWSH") or shutil.which("pwsh") or shutil.which("powershell")
BASH = shutil.which("bash") or "/bin/bash"

GB_KB = 1048576  # ps rss is in KB
# Where an Editor binary sits under a Unity Hub install folder (restart-unity.sh resolve_editor_from_version).
EDITOR_LAYOUT = ("Unity.app", "Contents", "MacOS", "Unity") if sys.platform == "darwin" else ("Editor", "Unity")
EVENT_BY_CODE = {2: "UNITY_RAM_RESTART_FAILED", 3: "UNITY_RAM_RESTART", 4: "UNITY_RAM_RESTART",
                 5: "UNITY_RAM_RESTART_SKIPPED", 124: "UNITY_RAM_GUARD_TIMEOUT"}

# `ps` stand-in: answers the three forms the guard and restart-unity.sh use from a table file
# ("pid ppid rss etime command"), switching to $FAKE_PS_AFTER once $FAKE_PS_SWITCH exists.
FAKE_PS = r"""#!/bin/bash
table="$FAKE_PS_TABLE"
if [ -n "${FAKE_PS_AFTER:-}" ] && [ -f "${FAKE_PS_SWITCH:-/nonexistent}" ]; then table="$FAKE_PS_AFTER"; fi
case "$*" in
  "-axo pid=,ppid=,rss=,etime=,command=") cat "$table" ;;
  "-axo pid=,command=") sed -E 's/^ *([0-9]+) +[0-9]+ +[0-9]+ +[^ ]+ +/\1 /' "$table" ;;
  "-o comm= -p "*) p="${@: -1}"
    awk -v p="$p" '$1 == p { sub(/^ *[0-9]+ +[0-9]+ +[0-9]+ +[^ ]+ +/, ""); sub(/ .*/, ""); print }' "$table" ;;
  *) echo "fake ps: unexpected args: $*" >&2; exit 1 ;;
esac
"""

# `top` stand-in (macOS: the guard reads each process's footprint there): $FAKE_TOP as the answer, else nothing
# -- never the real one, whose pids could match the fake table's.
FAKE_TOP = r"""#!/bin/bash
[ "$*" = "-l 1 -s 0 -stats pid,mem" ] || { echo "fake top: unexpected args: $*" >&2; exit 1; }
printf '%s' "${FAKE_TOP:-}"
"""

# restart-unity stand-in: logs its args, answers --status / --dry-run, kills (--no-launch) and opens
# (--open-only) per env. The kill switches the fake `ps` to its "after" table.
STUB_RESTART = r"""#!/bin/bash
printf '%s\n' "$*" >> "$STUB_RESTART_LOG"
case " $* " in
  *" --status "*) echo "project: stub"; echo "${STUB_STATUS:-NOT_RUNNING}"; exit 0 ;;
  *" --dry-run "*) echo "DRY_RUN kill=[stub] launch=no"; exit 0 ;;
  *" --no-launch "*)
    [ "${STUB_KILL_CODE:-0}" = 0 ] && [ -n "${FAKE_PS_SWITCH:-}" ] && touch "$FAKE_PS_SWITCH"
    echo "killed: stub"; echo "${STUB_KILL_LINE:-KILLED}"; exit "${STUB_KILL_CODE:-0}" ;;
  *" --open-only "*) echo "${STUB_OPEN_LINE:-OPENED pid=5151}"; exit "${STUB_OPEN_CODE:-0}" ;;
esac
echo "ERROR stub: unexpected call"; exit 9
"""

# Put in front of the REAL restart-unity.sh copy: it may only look, never kill or launch.
REAL_RESTART_SAFETY = ('case " $* " in *" --status "*|*" --dry-run "*) ;; '
                       '*) echo "ERROR test copy refuses a real restart"; exit 1 ;; esac\n')


def _extract(text, start_regex, end_line):
    m = re.search(start_regex, text, re.M)
    assert m, start_regex
    end = text.index(end_line, m.start())
    return text[m.start(): end + len(end_line)]


def _dead_pid():
    p = subprocess.Popen(["true"])
    p.wait()
    return p.pid


class _GuardTree:
    """<tmp>/repo with the guard, a restart-unity (stub or guarded real copy), a Unity project marker,
    a fake Editor binary, a fake `ps` and a private HOME."""

    def __init__(self, test, restart="stub"):
        self.tmp = Path(tempfile.mkdtemp(prefix="ram-guard-")).resolve()
        test.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "repo"
        scripts = self.root / ".claude" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(GUARD_SH, scripts / "unity-ram-guard.sh")
        self.guard = scripts / "unity-ram-guard.sh"
        skill = self.root / ".claude" / "skills" / "restart-unity" / "scripts"
        skill.mkdir(parents=True)
        self.restart = skill / "restart-unity.sh"
        if restart == "real":
            lines = (RESTART_DIR / "restart-unity.sh").read_text(encoding="utf-8").split("\n")
            self.restart.write_text("\n".join([lines[0], REAL_RESTART_SAFETY] + lines[1:]), encoding="utf-8")
        else:
            self.restart.write_text(STUB_RESTART, encoding="utf-8")
        (self.root / "ProjectSettings").mkdir()
        (self.root / "ProjectSettings" / "ProjectVersion.txt").write_text("m_EditorVersion: 6000.0.0f1\n",
                                                                          encoding="utf-8")
        # The project's version installed in a Unity Hub folder that the (private) HOME's Hub settings name:
        # the binary restart-unity.sh --open-only would start.
        self.hub = self.tmp / "Hub" / "Editor"
        self.exe = self.install(self.hub, "6000.0.0f1")
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        (self.bin / "ps").write_text(FAKE_PS, encoding="utf-8")
        (self.bin / "ps").chmod(0o755)
        (self.bin / "top").write_text(FAKE_TOP, encoding="utf-8")
        (self.bin / "top").chmod(0o755)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.set_hub(self.hub)
        self.table = self.tmp / "ps-table.txt"
        self.after = self.tmp / "ps-after.txt"
        self.switch = self.tmp / "restarted.flag"
        self.restart_log = self.tmp / "restart-args.log"

    @staticmethod
    def install(base, version):
        exe = base.joinpath(version, *EDITOR_LAYOUT)
        exe.parent.mkdir(parents=True)
        exe.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        exe.chmod(0o755)
        return exe

    def set_hub(self, folder):
        # Unity Hub's secondaryInstallPath.json (macOS and Linux locations): a JSON string.
        for rel in (("Library", "Application Support", "UnityHub"), (".config", "UnityHub")):
            d = self.home.joinpath(*rel)
            d.mkdir(parents=True, exist_ok=True)
            (d / "secondaryInstallPath.json").write_text(json.dumps(str(folder)), encoding="utf-8")

    def editor(self, pid, rss_kb, etime="01:00:00", ppid=1, extra="", exe=None):
        return f"{pid:>6} {ppid:>5} {rss_kb:>9} {etime} {exe or self.exe} -projectPath {self.root}{extra}"

    def proc(self, pid, ppid, rss_kb, etime, command):
        return f"{pid:>6} {ppid:>5} {rss_kb:>9} {etime} {command}"

    def set_table(self, rows, after=None):
        self.table.write_text("\n".join(rows) + "\n", encoding="utf-8")
        if after is not None:
            self.after.write_text("".join(r + "\n" for r in after), encoding="utf-8")

    def run(self, *args, limit="1", **env):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("STUB_", "FAKE_PS"))}
        e.update(PATH=str(self.bin) + os.pathsep + os.environ.get("PATH", ""), HOME=str(self.home),
                 FAKE_PS_TABLE=str(self.table), FAKE_PS_AFTER=str(self.after) if self.after.exists() else "",
                 FAKE_PS_SWITCH=str(self.switch), STUB_RESTART_LOG=str(self.restart_log),
                 BACKLOG_UNITY_RAM_LIMIT_GB=limit)
        e.update(env)
        return subprocess.run([BASH, str(self.guard), *args], capture_output=True, text=True, encoding="utf-8",
                              env=e, timeout=120)

    def restart_calls(self):
        return self.restart_log.read_text(encoding="utf-8").splitlines() if self.restart_log.exists() else []


# ===========================================================================
# unity-ram-guard.sh
# ===========================================================================
class GuardLimitTests(unittest.TestCase):
    CASES = {
        "": "limit 10 GB (default, BACKLOG_UNITY_RAM_LIMIT_GB unset)",
        "12": "limit 12 GB (BACKLOG_UNITY_RAM_LIMIT_GB=12)",
        "8,5": "limit 8.5 GB (BACKLOG_UNITY_RAM_LIMIT_GB=8,5)",
        "12GB": "limit 12 GB (BACKLOG_UNITY_RAM_LIMIT_GB=12GB)",
        " 7.25 gib ": "limit 7.25 GB (BACKLOG_UNITY_RAM_LIMIT_GB=7.25 gib)",
        "abc": "limit 10 GB (default, BACKLOG_UNITY_RAM_LIMIT_GB invalid)",
    }

    def config(self, value, script=GUARD_SH):
        env = dict(os.environ, BACKLOG_UNITY_RAM_LIMIT_GB=value)
        if script == GUARD_SH:
            cmd = [BASH, str(script), "--config"]
        else:
            cmd = [PWSH, "-NoProfile", "-NonInteractive", "-File", str(script), "-Config"]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.splitlines()

    def test_config_parses_the_limit(self):
        for value, expected in self.CASES.items():
            with self.subTest(value=value):
                lines = self.config(value)
                self.assertTrue(lines[-1].startswith("unity-ram-guard: " + expected + " - before each task"), lines)
                if value == "abc":
                    self.assertIn("WARNING: BACKLOG_UNITY_RAM_LIMIT_GB='abc' is not a number of GB", lines[0])
                else:
                    self.assertEqual(len(lines), 1, lines)
        self.assertEqual(self.config("0"), [
            "unity-ram-guard: off (BACKLOG_UNITY_RAM_LIMIT_GB=0) - the Editor is never restarted for its memory"])

    def test_off_and_bad_arguments(self):
        r = subprocess.run([BASH, str(GUARD_SH)], capture_output=True, text=True,
                           env=dict(os.environ, BACKLOG_UNITY_RAM_LIMIT_GB="0"), timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "unity-ram-guard: off (BACKLOG_UNITY_RAM_LIMIT_GB=0) - not measured"))
        for args in (["--boot-wait", "x"], ["--min-age"], ["--boot-wait", "1234567890"]):
            with self.subTest(args=args):
                r = subprocess.run([BASH, str(GUARD_SH), *args], capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn("needs whole seconds", r.stdout)

    @unittest.skipUnless(PWSH, "needs PowerShell (pwsh)")
    def test_ps1_config_matches_bash(self):
        for value in list(self.CASES) + ["0"]:
            with self.subTest(value=value):
                sh = self.config(value)
                ps = [l.replace("private memory", "memory") for l in self.config(value, GUARD_PS)]
                self.assertEqual(sh, ps)

    def test_ps1_is_pure_ascii(self):
        # Windows PowerShell 5.1 reads a BOM-less .ps1 as ANSI.
        GUARD_PS.read_bytes().decode("ascii")
        LOOP_PS.read_bytes().decode("ascii")


class GuardMeasureTests(unittest.TestCase):
    def test_no_editor_of_this_project(self):
        t = _GuardTree(self)
        t.set_table([t.proc(10, 1, 4 * GB_KB, "02:00:00", f"{t.exe} -projectPath /some/other/project"),
                     t.proc(11, 1, 1000, "02:00:00", "/bin/zsh -l")])
        r = t.run()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(r.stdout.strip(), "unity-ram-guard: no Unity Editor has this project open - nothing to measure")
        self.assertEqual(t.restart_calls(), [])

    def test_counts_the_editor_and_its_own_children_only(self):
        t = _GuardTree(self)
        t.set_table([
            t.editor(4242, GB_KB),
            t.proc(4243, 4242, GB_KB // 2, "30:00", f"{t.exe} -batchMode -name AssetImportWorker0 -projectPath {t.root} -logFile x"),
            t.proc(4244, 4242, 3 * GB_KB, "30:00", "/usr/local/bin/adb fork-server server"),
            # an older "child" = a recycled parent PID, not counted
            t.proc(4245, 4242, 5 * GB_KB, "3-00:00:00", f"{t.exe.parent}/Helpers/ShaderCompiler"),
        ])
        r = t.run(limit="10")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Unity Editor (pid 4242) holds 1.50 GB memory (Editor 1.00 GB + 1 of its own child "
                      "process(es) 0.50 GB); limit 10 GB (BACKLOG_UNITY_RAM_LIMIT_GB=10) - OK, no restart", r.stdout)
        self.assertNotIn("fake top", r.stderr)
        # Over the limit, dry run: the outsider is named before the (dry) restart.
        r = t.run("--dry-run", limit="1", STUB_STATUS="RUNNING gui=4242 pids=[4242 4243]")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("at or above the limit", r.stdout)
        self.assertIn("the restart also closes what runs under the Editor: adb (pid 4244)", r.stdout)
        self.assertIn("dry run - would kill it with restart-unity.sh --no-launch:", r.stdout)
        self.assertIn("  DRY_RUN kill=[stub] launch=no", r.stdout)
        self.assertIn("dry run - then reopen it with restart-unity.sh --open-only (Unity 6000.0.0f1, "
                      f"-ignoreCompilerErrors): {t.exe}", r.stdout)
        self.assertEqual(t.restart_calls(), [f"--status --project {t.root}",
                                             f"--dry-run --no-launch --project {t.root}"])

    @unittest.skipUnless(sys.platform == "darwin", "macOS counts compressed pages through top")
    def test_macos_counts_the_footprint(self):
        t = _GuardTree(self)
        t.set_table([t.editor(4242, 3 * GB_KB),
                     t.proc(4243, 4242, GB_KB, "30:00", f"{t.exe} -batchMode -name AssetImportWorker0 -projectPath {t.root}")])
        head = "Processes: 700 total, 4 running\nPhysMem: 30G used\n\nPID    MEM\n"
        for top, total in (("", "4.00"),                                        # no answer: resident memory, as before
                           (head + "4242   48G+\n4243   512M\n", "49.00"),    # max(3, 48) + max(1, 0.5)
                           (head + "4242   N/A\n9999   90G\n", "4.00"),       # unreadable / another process
                           ("4242   48G\n", "4.00")):                          # no header: not an answer
            r = t.run(limit="100", FAKE_TOP=top)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(f"holds {total} GB memory", r.stdout, top)

    def test_skip_rules(self):
        cases = {
            "young": ([lambda t: t.editor(4242, 2 * GB_KB, etime="05:00")], "the Editor started 5 min ago"),
            "ide": ([lambda t: t.editor(4242, 2 * GB_KB),
                     lambda t: t.proc(4250, 4242, 1000, "10:00", "/Applications/Cursor.app/Contents/MacOS/Cursor --x")],
                    "Cursor (pid 4250) runs inside that Editor's process tree"),
            # Claude Code as its native binary, and run by node from its npm package.
            "claude-exe": ([lambda t: t.editor(4242, 2 * GB_KB),
                            lambda t: t.proc(4252, 4242, 1000, "10:00", "/home/dev/.local/bin/claude.exe --continue")],
                           "claude.exe (pid 4252) runs inside that Editor's process tree"),
            "claude-node": ([lambda t: t.editor(4242, 2 * GB_KB),
                             lambda t: t.proc(4253, 4242, 1000, "10:00",
                                              "/usr/local/bin/node /usr/local/lib/node_modules/@anthropic-ai/claude-code/cli.js")],
                            "node (pid 4253) runs inside that Editor's process tree"),
            "foreign": ([lambda t: t.editor(4242, 2 * GB_KB),
                         lambda t: t.proc(4251, 4242, 1000, "10:00", f"{t.exe} -projectPath /elsewhere/Other")],
                        "another project's Unity runs inside that Editor's process tree (pid 4251, /elsewhere/Other)"),
            "status-disagrees": ([lambda t: t.editor(4242, 2 * GB_KB)],
                                 "restart-unity.sh does not list Editor pid 4242 as this project's (NOT_RUNNING)"),
            # --open-only reopens the ProjectVersion.txt version from the Hub folders: not installed there -> skip.
            "other-version": ([lambda t: t.editor(4242, 2 * GB_KB)],
                              "restart-unity.sh --open-only would find no Unity 6000.9.9f1 (ProjectVersion.txt) to "
                              "reopen the project with: it looks only in {hub}, "),
            "no-version": ([lambda t: t.editor(4242, 2 * GB_KB)],
                           "no m_EditorVersion in ProjectSettings/ProjectVersion.txt"),
        }
        versions = {"other-version": "m_EditorVersion: 6000.9.9f1\n", "no-version": "m_EditorVersionWithRevision: x\n"}
        for name, (rows, expected) in cases.items():
            with self.subTest(name):
                t = _GuardTree(self)
                t.set_table([row(t) for row in rows])
                env = {}
                if name in versions:  # get past the status check, stop at the version check
                    (t.root / "ProjectSettings" / "ProjectVersion.txt").write_text(versions[name], encoding="utf-8")
                    env["STUB_STATUS"] = "RUNNING gui=4242 pids=[4242]"
                expected = expected.format(exe=t.exe, hub=t.hub)
                r = t.run(**env)  # stub status = NOT_RUNNING otherwise
                self.assertEqual(r.returncode, 5, r.stdout)
                self.assertIn("SKIPPED - " + expected, r.stdout)
                self.assertNotIn("restarting it", r.stdout)
                calls = t.restart_calls()
                self.assertTrue(all("--status" in c for c in calls), calls)

    def test_dry_run_with_the_real_restart_script(self):
        """The guard and the shipped restart-unity.sh agree on which processes are this project's."""
        t = _GuardTree(self, restart="real")
        t.set_table([
            t.editor(4242, 2 * GB_KB, extra=" -useHub"),
            t.proc(4243, 4242, 1000, "30:00", f"{t.exe} -batchMode -name AssetImportWorker0 -projectPath {t.root} -logFile x"),
            t.proc(4300, 1, 3 * GB_KB, "02:00:00", f"{t.exe} -projectPath {t.root}-copy"),
        ])
        r = t.run("--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("dry run - would kill it with restart-unity.sh --no-launch:", r.stdout)
        self.assertIn("  editor sẽ mở: (không mở, --no-launch)", r.stdout)
        self.assertIn("  DRY_RUN kill=[4242 4243] launch=no", r.stdout)
        self.assertIn("then reopen it with restart-unity.sh --open-only (Unity 6000.0.0f1, -ignoreCompilerErrors)",
                      r.stdout)
        # A real restart is refused by the test copy: the guard reports it, nothing else happens.
        r = t.run("--boot-wait", "0")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("ERROR test copy refuses a real restart", r.stdout)


class GuardKillSetTests(unittest.TestCase):
    """restart-unity.sh --status must list nothing but this project's own Unity processes: an older
    restart-unity.sh matched -projectPath as a prefix, so a nested project's Editor would be killed with it."""

    def test_nested_worktree_editor_not_taken_by_the_real_restart_script(self):
        t = _GuardTree(self, restart="real")
        nested = f"{t.root}/.claude/worktrees/feat"
        t.set_table([
            t.editor(4242, 2 * GB_KB),
            t.proc(4243, 4242, 1000, "30:00", f"{t.exe} -batchMode -name AssetImportWorker0 -projectPath {t.root} -logFile x"),
            t.proc(4300, 1, GB_KB, "02:00:00", f"{t.exe} -projectPath {nested}"),
        ])
        # restart-unity.sh matches -projectPath exactly: the nested Editor is neither listed nor in the kill plan.
        r = t.run("--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("also lists", r.stdout)
        self.assertRegex(r.stdout, r"DRY_RUN kill=\[4242 4243\] launch=no")
        self.assertNotIn("4300", r.stdout.split("would kill it", 1)[-1])

    def test_every_extra_pid_is_named(self):
        t = _GuardTree(self)
        nested = f"{t.root}/.claude/worktrees/x"
        rows = [t.editor(4242, 2 * GB_KB),
                t.proc(4243, 4242, 1000, "30:00", f"{t.exe} -batchMode -name AssetImportWorker0 -projectPath {t.root} -logFile x"),
                t.proc(4300, 1, GB_KB, "02:00:00", f"{t.exe} -projectPath {nested}")]
        variant = str(t.root).swapcase()
        rows.append(t.proc(4301, 1, GB_KB, "02:00:00", f"{t.exe} -projectPath {variant}"))
        t.set_table(rows)
        r = t.run("--dry-run", STUB_STATUS="RUNNING gui=4242 pids=[4242 4243 4300 4301 4999]")
        self.assertEqual(r.returncode, 5, r.stdout)
        if sys.platform == "darwin":   # a case-insensitive file system: the case variant IS this project
            listed = f"pid 4300 ({nested}), pid 4999 (no longer running)"
        else:
            listed = f"pid 4300 ({nested}), pid 4301 ({variant}), pid 4999 (no longer running)"
        self.assertIn(f"SKIPPED - restart-unity.sh also lists {listed} as this project's", r.stdout)
        self.assertEqual(t.restart_calls(), [f"--status --project {t.root}"])

    def test_this_projects_own_workers_are_not_extra(self):
        t = _GuardTree(self)
        t.set_table([t.editor(4242, 2 * GB_KB),
                      t.proc(4243, 4242, 1000, "30:00", f"{t.exe} -batchMode -name AssetImportWorker0 -projectPath {t.root} -logFile x"),
                      # an orphan batch build of this very project, outside the Editor's tree
                      t.proc(4244, 1, 1000, "30:00", f"{t.exe} -batchmode -quit -projectPath {t.root}/ -buildTarget x")])
        r = t.run("--dry-run", STUB_STATUS="RUNNING gui=4242 pids=[4242 4243 4244]")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("dry run - would kill it with restart-unity.sh --no-launch:", r.stdout)


class GuardReopenBinaryTests(unittest.TestCase):
    """The Editor is restarted only when restart-unity.sh --open-only would start that very binary again:
    the m_EditorVersion of ProjectVersion.txt from the Unity Hub folders (secondaryInstallPath.json,
    /Applications/Unity/Hub/Editor, /Applications/Unity; Linux: ~/Unity/Hub/Editor, /opt/unity/editors)."""

    STATUS = "RUNNING gui=4242 pids=[4242]"

    def test_editor_installed_outside_the_hub_folders(self):
        t = _GuardTree(self)
        custom = t.install(t.tmp / "Custom", "6000.0.0f1")   # right version folder, not where --open-only looks
        t.set_table([t.editor(4242, 2 * GB_KB, exe=custom)])
        for args in (["--dry-run"], ["--boot-wait", "0"]):
            with self.subTest(args=args):
                r = t.run(*args, STUB_STATUS=self.STATUS)
                self.assertEqual(r.returncode, 5, r.stdout)
                self.assertIn(f"SKIPPED - the Editor runs {custom}, but the reopen (restart-unity.sh --open-only) "
                              f"starts {t.exe} (Unity 6000.0.0f1 of ProjectVersion.txt, from the Unity Hub folders)",
                              r.stdout)
                self.assertEqual(t.restart_calls()[-1], f"--status --project {t.root}")

    def test_version_missing_from_the_hub_folders(self):
        t = _GuardTree(self)
        empty = t.tmp / "EmptyHub"
        empty.mkdir()
        t.set_hub(empty)
        t.set_table([t.editor(4242, 2 * GB_KB)])   # its path still has the /6000.0.0f1/ folder
        r = t.run("--boot-wait", "0", STUB_STATUS=self.STATUS)
        self.assertEqual(r.returncode, 5, r.stdout)
        self.assertIn("SKIPPED - restart-unity.sh --open-only would find no Unity 6000.0.0f1 (ProjectVersion.txt) "
                      f"to reopen the project with: it looks only in {empty}, ", r.stdout)
        self.assertEqual(t.restart_calls(), [f"--status --project {t.root}"])

    def test_same_binary_through_a_symlink(self):
        t = _GuardTree(self)
        link = t.tmp / "HubLink"
        link.symlink_to(t.tmp / "Hub", target_is_directory=True)
        via_link = link.joinpath("Editor", "6000.0.0f1", *EDITOR_LAYOUT)
        t.set_table([t.editor(4242, 2 * GB_KB, exe=via_link)])
        r = t.run("--dry-run", STUB_STATUS=self.STATUS)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("dry run - then reopen it with restart-unity.sh --open-only (Unity 6000.0.0f1, "
                      f"-ignoreCompilerErrors): {t.exe}", r.stdout)

    @unittest.skipUnless(sys.platform == "darwin", "case-insensitive file system (macOS default)")
    def test_case_variant_of_the_same_binary_on_macos(self):
        t = _GuardTree(self)
        variant = Path(str(t.exe).replace("/Hub/Editor/", "/hub/editor/"))
        if not variant.exists():
            self.skipTest("this volume is case-sensitive")
        t.set_table([t.editor(4242, 2 * GB_KB, exe=variant)])
        r = t.run("--dry-run", STUB_STATUS=self.STATUS)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_lookup_is_the_one_restart_unity_uses(self):
        def lines(text, start, keys):
            body = text[text.index(start):]
            body = body[:body.index("\n}\n")]
            return [l.strip() for l in body.splitlines() if l.strip().startswith(keys)]
        sh_keys = ('sip="', "for base in ", 'cand="')
        restart = (RESTART_DIR / "restart-unity.sh").read_text(encoding="utf-8")
        guard = GUARD_SH.read_text(encoding="utf-8")
        ours = lines(guard, "resolve_reopen_editor() {", sh_keys)
        self.assertEqual(len(ours), 6)
        self.assertEqual(ours, lines(restart, "resolve_editor_from_version() {", sh_keys))
        self.assertIn('[ -x "$cand" ]', guard[guard.index("resolve_reopen_editor() {"):])
        ps_keys = ("$sipFile = ", "$sip = ", '$bases += "', "$cand = ", "if (Test-Path $cand)")
        restart_ps = (RESTART_DIR / "restart-unity.ps1").read_bytes().decode("utf-8-sig")
        guard_ps = GUARD_PS.read_text(encoding="ascii")
        ours = [l.split(" {")[0] if l.startswith("if (Test-Path $cand)") else l
                for l in lines(guard_ps, "function Resolve-ReopenEditor(", ps_keys)]
        theirs = [l.split(" {")[0] if l.startswith("if (Test-Path $cand)") else l
                  for l in lines(restart_ps, "function Resolve-EditorFromVersion {", ps_keys)]
        self.assertEqual(len(ours), 5)
        self.assertEqual([l.replace("([string](Get-Content $sipFile -Raw))", "(Get-Content $sipFile -Raw)")
                          for l in ours], theirs)


class GuardRestartTests(unittest.TestCase):
    def test_kill_then_open_only(self):
        for open_line in ("OPENED pid=5151", "ALREADY_RUNNING pid=5151"):  # both = an Editor runs again
            with self.subTest(open_line):
                t = _GuardTree(self)
                t.set_table([t.editor(4242, 2 * GB_KB)])
                r = t.run("--boot-wait", "0", STUB_STATUS="RUNNING gui=4242 pids=[4242]", STUB_OPEN_LINE=open_line)
                self.assertEqual(r.returncode, 3, r.stdout)
                self.assertIn("restarting it with /restart-unity: kill -9 (unsaved Editor changes are lost), then "
                              "reopen with -ignoreCompilerErrors", r.stdout)
                self.assertIn("  KILLED\n", r.stdout)
                self.assertIn(f"  {open_line}\n", r.stdout)
                self.assertIn("restarted - boot not awaited (--boot-wait 0)", r.stdout)
                self.assertNotIn("WARNING", r.stdout)
                self.assertEqual(t.restart_calls(), [f"--status --project {t.root}",
                                                     f"--no-launch --project {t.root}",
                                                     f"--open-only --project {t.root}"])

    def test_kill_failed_with_the_old_editor_still_running(self):
        t = _GuardTree(self)
        live = subprocess.Popen(["sleep", "120"])
        self.addCleanup(live.wait)
        self.addCleanup(live.kill)
        t.set_table([t.editor(live.pid, 2 * GB_KB)])
        r = t.run("--boot-wait", "0", STUB_STATUS=f"RUNNING gui={live.pid} pids=[{live.pid}]",
                  STUB_KILL_CODE="1", STUB_KILL_LINE="ERROR process still alive after kill -9")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(f"RESTART FAILED - restart-unity.sh --no-launch exited 1 (ERROR process still alive after kill "
                      f"-9) and the Editor still runs (pid {live.pid}); nothing reopened", r.stdout)
        self.assertFalse(any("--open-only" in c for c in t.restart_calls()), t.restart_calls())

    def test_kill_error_but_editor_gone_still_reopens(self):
        t = _GuardTree(self)
        dead = _dead_pid()
        t.set_table([t.editor(dead, 2 * GB_KB)])
        r = t.run("--boot-wait", "0", STUB_STATUS=f"RUNNING gui={dead} pids=[{dead}]",
                  STUB_KILL_CODE="1", STUB_KILL_LINE="ERROR odd")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("WARNING: restart-unity.sh --no-launch exited 1 (ERROR odd), but the Editor is gone - reopening "
                      "it", r.stdout)
        self.assertEqual(t.restart_calls()[-1], f"--open-only --project {t.root}")

    def test_open_error_after_the_kill_without_waiting(self):
        t = _GuardTree(self)
        t.set_table([t.editor(4242, 2 * GB_KB)])
        r = t.run("--boot-wait", "0", STUB_STATUS="RUNNING gui=4242 pids=[4242]",
                  STUB_OPEN_CODE="1", STUB_OPEN_LINE="ERROR open failed")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("WARNING: restart-unity.sh --open-only exited 1 (ERROR open failed) after the kill - waiting to "
                      "see whether a new Editor comes up", r.stdout)
        self.assertIn("RESTART FAILED - the Editor was killed and restart-unity.sh --open-only reported an error "
                      "(ERROR open failed); boot not awaited", r.stdout)

    def test_waits_for_the_new_editors_bridge(self):
        t = _GuardTree(self)
        (t.root / "Packages").mkdir()
        (t.root / "Packages" / "manifest.json").write_text('{"dependencies": {"com.anklebreaker.unity-mcp": "x"}}',
                                                           encoding="utf-8")
        registry = t.home / ".local" / "share" / "UnityMCP" / "instances.json"
        registry.parent.mkdir(parents=True)
        registry.write_text('[{"port": 7890, "processId": 5151, "projectPath": "x"}]', encoding="utf-8")
        t.set_table([t.editor(4242, 2 * GB_KB)], after=[t.editor(5151, GB_KB // 2, etime="00:10")])
        r = t.run("--boot-wait", "60", STUB_STATUS="RUNNING gui=4242 pids=[4242]")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertRegex(r.stdout, r"OK - the new Editor is up \(Unity MCP bridge registered\) after \d+s")

    def test_killed_and_never_back_is_a_failed_restart(self):
        t = _GuardTree(self)
        dead = _dead_pid()
        t.set_table([t.editor(dead, 2 * GB_KB)], after=[])
        r = t.run("--boot-wait", "60", STUB_STATUS=f"RUNNING gui={dead} pids=[{dead}]",
                  STUB_OPEN_CODE="1", STUB_OPEN_LINE="ERROR VERSION_NOT_INSTALLED:6000.0.0f1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertRegex(r.stdout, r"RESTART FAILED - the Editor was killed but no new Editor came up for this "
                                   r"project after \d+s \(restart-unity.sh --open-only: ERROR "
                                   r"VERSION_NOT_INSTALLED:6000.0.0f1\)")

    def test_shipped_restart_script_keeps_the_interface_the_guard_uses(self):
        sh = (RESTART_DIR / "restart-unity.sh").read_text(encoding="utf-8")
        ps = (RESTART_DIR / "restart-unity.ps1").read_bytes().decode("utf-8-sig")
        for flag in ("--status)", "--dry-run)", "--project)", "--no-launch)", "--open-only)"):
            self.assertIn(flag, sh)
        self.assertIn('echo "RUNNING gui=${GUI_PID:-none} pids=[$PIDS]"', sh)
        for line in ('echo "KILLED"', 'echo "ALREADY_RUNNING pid=$GUI_PID"', 'echo "OPENED pid=$NEW_PID"',
                     '[ "$OPEN_ONLY" = 1 ] && EXTRA_ARGS+=(-ignoreCompilerErrors)'):
            self.assertIn(line, sh)
        for param in ("[switch]$Status", "[switch]$DryRun", "[string]$Project", "[switch]$NoLaunch", "[switch]$OpenOnly"):
            self.assertIn(param, ps)
        self.assertIn('" pids=[$($running.ProcessId -join \' \')]"', ps)
        for line in ('Write-Output "KILLED"', 'Write-Output "ALREADY_RUNNING pid=$($gui.ProcessId)"',
                     "'OPENED'", 'if ($OpenOnly) { $launchArgs += "-ignoreCompilerErrors" }'):
            self.assertIn(line, ps)
        guard_ps = GUARD_PS.read_text(encoding="ascii")
        guard_sh = GUARD_SH.read_text(encoding="utf-8")
        self.assertIn("'..\\skills\\restart-unity\\scripts\\restart-unity.ps1'", guard_ps)
        self.assertIn('RESTART_SCRIPT="$SCRIPT_DIR/../skills/restart-unity/scripts/restart-unity.sh"', guard_sh)
        # Both twins: status check, then kill (-NoLaunch), then reopen (-OpenOnly); dry run = -DryRun -NoLaunch.
        sh_calls = re.findall(r'bash "\$RESTART_SCRIPT" ([^"]*?)--project', guard_sh)
        ps_calls = re.findall(r"Invoke-RestartUnity @\(([^)]*)\)", guard_ps)
        self.assertEqual([c.strip() for c in sh_calls], ["--status", "--dry-run --no-launch", "--no-launch", "--open-only"])
        self.assertEqual(ps_calls, ["'-Status'", "'-DryRun', '-NoLaunch'", "'-NoLaunch'", "'-OpenOnly'"])


# The ps1 guard on any OS: Get-CimInstance answers one fake Unity.exe (+ $env:EXTRA_PROCS, JSON), `powershell`
# runs pwsh, and the restart-unity.ps1 next to it is a stand-in that logs its switches. $env:ProgramFiles and
# $env:APPDATA point into the temp tree, so the guard's Unity Hub lookup finds the fake install there.
PS_FAKE_RESTART = r"""param([switch]$Status, [switch]$DryRun, [switch]$NoLaunch, [switch]$OpenOnly, [string]$Project = "")
Add-Content -LiteralPath $env:CALLS -Value ((@('Status', 'DryRun', 'NoLaunch', 'OpenOnly') | Where-Object { (Get-Variable $_).Value.IsPresent }) -join ' ')
if ($Status) { Write-Output "RUNNING gui=$env:EPID pids=[$env:EPID$env:STATUS_EXTRA]"; exit 0 }
if ($DryRun) { Write-Output "DRY_RUN kill=[$env:EPID] launch=no"; exit 0 }
if ($NoLaunch) { Write-Output $env:KILL_LINE; exit [int]$env:KILL_CODE }
if ($OpenOnly) { Write-Output $env:OPEN_LINE; exit [int]$env:OPEN_CODE }
exit 9
"""
PS_RUN = r"""param([string]$Version = '6000.0.0f1')
function powershell { & $env:PW -NoProfile -File $args[4] @($args | Select-Object -Skip 5) }
function Get-CimInstance {
    [CmdletBinding()] param([Parameter(Position = 0)]$ClassName, $Filter, $OperationTimeoutSec)
    $root = (Resolve-Path (Join-Path $env:GUARD_DIR '..\..')).Path -replace '/', '\'
    $exe = if ($env:EDITOR_EXE) { $env:EDITOR_EXE } else { "$env:ProgramFiles\Unity\Hub\Editor\$Version\Editor\Unity.exe" }
    [pscustomobject]@{ ProcessId = [uint32]$env:EPID; ParentProcessId = [uint32]1; Name = 'Unity.exe'; ExecutablePath = $exe
        CommandLine = "`"$exe`" -projectpath $root -useHub"; PrivatePageCount = [uint64](3GB); CreationDate = (Get-Date).AddHours(-2) }
    if ($env:EXTRA_PROCS) {
        foreach ($x in @($env:EXTRA_PROCS | ConvertFrom-Json)) {
            [pscustomobject]@{ ProcessId = [uint32]$x.pid; ParentProcessId = [uint32]$x.ppid; Name = $x.name; ExecutablePath = $x.exe
                CommandLine = $x.cmd.Replace('<root>', $root); PrivatePageCount = [uint64](1MB); CreationDate = (Get-Date).AddHours(-1) }
        }
    }
}
& (Join-Path $env:GUARD_DIR 'unity-ram-guard.ps1') @args
exit $LASTEXITCODE
"""


@unittest.skipUnless(PWSH, "needs PowerShell (pwsh)")
class GuardPs1RestartFlowTests(unittest.TestCase):
    def run_ps(self, *args, version="6000.0.0f1", installed=True, **env):
        tmp = Path(tempfile.mkdtemp(prefix="ram-guard-ps-")).resolve()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.pf = tmp / "pf"
        self.reopen = self.pf / "Unity" / "Hub" / "Editor" / "6000.0.0f1" / "Editor" / "Unity.exe"
        if installed:  # the project's version, where restart-unity.ps1 -OpenOnly looks for it
            self.reopen.parent.mkdir(parents=True)
            self.reopen.write_text("", encoding="utf-8")
        (tmp / "appdata").mkdir()
        scripts = tmp / "repo" / ".claude" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(GUARD_PS, scripts / "unity-ram-guard.ps1")
        skill = tmp / "repo" / ".claude" / "skills" / "restart-unity" / "scripts"
        skill.mkdir(parents=True)
        (skill / "restart-unity.ps1").write_text(PS_FAKE_RESTART, encoding="utf-8")
        (tmp / "repo" / "ProjectSettings").mkdir()
        (tmp / "repo" / "ProjectSettings" / "ProjectVersion.txt").write_text("m_EditorVersion: 6000.0.0f1\n",
                                                                             encoding="utf-8")
        (tmp / "run.ps1").write_text(PS_RUN, encoding="utf-8")
        e = dict(os.environ, PW=PWSH, GUARD_DIR=str(scripts), CALLS=str(tmp / "calls"), BACKLOG_UNITY_RAM_LIMIT_GB="1",
                 EPID=str(_dead_pid()), KILL_LINE="KILLED", KILL_CODE="0", OPEN_LINE="OPENED pid=5151", OPEN_CODE="0",
                 ProgramFiles=str(self.pf), APPDATA=str(tmp / "appdata"), STATUS_EXTRA="", EXTRA_PROCS="", EDITOR_EXE="")
        e.update(env)
        r = subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(tmp / "run.ps1"), "-Version", version,
                            *args], capture_output=True, text=True, encoding="utf-8", env=e, timeout=180)
        calls = (tmp / "calls").read_text(encoding="utf-8").splitlines() if (tmp / "calls").exists() else []
        return r, calls

    def test_two_steps_and_their_failures(self):
        r, calls = self.run_ps("-DryRun")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(calls, ["Status", "DryRun NoLaunch"])
        self.assertIn(f"then reopen it with restart-unity.ps1 -OpenOnly (Unity 6000.0.0f1, -ignoreCompilerErrors): "
                      f"{self.reopen}", r.stdout)
        r, calls = self.run_ps("-BootWaitSec", "0")
        self.assertEqual((r.returncode, calls), (3, ["Status", "NoLaunch", "OpenOnly"]), r.stdout + r.stderr)
        self.assertIn("restarted - boot not awaited (-BootWaitSec 0)", r.stdout)
        live = subprocess.Popen(["sleep", "120"])
        self.addCleanup(live.wait)
        self.addCleanup(live.kill)
        r, calls = self.run_ps("-BootWaitSec", "0", EPID=str(live.pid), KILL_LINE="ERROR still alive", KILL_CODE="1")
        self.assertEqual((r.returncode, calls), (2, ["Status", "NoLaunch"]), r.stdout + r.stderr)
        self.assertIn(f"and the Editor still runs (pid {live.pid}); nothing reopened", r.stdout)
        r, calls = self.run_ps("-BootWaitSec", "0", OPEN_LINE="ERROR VERSION_NOT_INSTALLED:6000.0.0f1", OPEN_CODE="1")
        self.assertEqual((r.returncode, calls), (2, ["Status", "NoLaunch", "OpenOnly"]), r.stdout + r.stderr)
        self.assertIn("RESTART FAILED - the Editor was killed and restart-unity.ps1 -OpenOnly reported an error (ERROR "
                      "VERSION_NOT_INSTALLED:6000.0.0f1); boot not awaited", r.stdout)
        r, calls = self.run_ps("-BootWaitSec", "0", version="2022.3.1f1")
        self.assertEqual((r.returncode, calls), (5, ["Status"]), r.stdout + r.stderr)
        self.assertIn(f"SKIPPED - the Editor runs {self.pf}\\Unity\\Hub\\Editor\\2022.3.1f1\\Editor\\Unity.exe, "
                      f"but the reopen (restart-unity.ps1 -OpenOnly) starts {self.reopen} (Unity 6000.0.0f1", r.stdout)

    def test_kill_set_reopen_binary_and_interactive_skips(self):
        # restart-unity.ps1 -Status listing another project's Unity.exe, or a pid that is gone.
        nested = json.dumps([{"pid": 4300, "ppid": 1, "name": "Unity.exe", "exe": "x",
                              "cmd": "Unity.exe -projectpath <root>\\.claude\\worktrees\\feat"}])
        r, calls = self.run_ps("-DryRun", STATUS_EXTRA=" 4300 4999", EXTRA_PROCS=nested)
        self.assertEqual((r.returncode, calls), (5, ["Status"]), r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"SKIPPED - restart-unity\.ps1 also lists pid 4300 \([^)]*\\\.claude\\worktrees\\feat\), "
                                   r"pid 4999 \(no longer running\) as this project's, so its forced kill would take "
                                   r"that process down too; not restarted")
        # This project's own worker is not extra.
        worker = json.dumps([{"pid": 4301, "ppid": 1, "name": "Unity.exe", "exe": "x",
                              "cmd": "Unity.exe -batchmode -projectpath <root> -name AssetImportWorker0"}])
        r, calls = self.run_ps("-DryRun", STATUS_EXTRA=" 4301", EXTRA_PROCS=worker)
        self.assertEqual((r.returncode, calls), (0, ["Status", "DryRun NoLaunch"]), r.stdout + r.stderr)
        # The right version folder outside the Unity Hub folders -OpenOnly searches.
        custom = "D:\\Tools\\6000.0.0f1\\Editor\\Unity.exe"
        r, calls = self.run_ps("-BootWaitSec", "0", EDITOR_EXE=custom)
        self.assertEqual((r.returncode, calls), (5, ["Status"]), r.stdout + r.stderr)
        self.assertIn(f"SKIPPED - the Editor runs {custom}, but the reopen (restart-unity.ps1 -OpenOnly) starts "
                      f"{self.reopen} (Unity 6000.0.0f1", r.stdout)
        # The project's version installed nowhere -OpenOnly looks.
        r, calls = self.run_ps("-BootWaitSec", "0", installed=False)
        self.assertEqual((r.returncode, calls), (5, ["Status"]), r.stdout + r.stderr)
        self.assertIn("SKIPPED - restart-unity.ps1 -OpenOnly would find no Unity 6000.0.0f1 (ProjectVersion.txt) to "
                      f"reopen the project with: it looks only in {self.pf}\\Unity\\Hub\\Editor, {self.pf}\\Unity;",
                      r.stdout)
        # Claude Code run by node under the Editor (opened from Unity).
        node = json.dumps([{"pid": 4400, "ppid": 0, "name": "node.exe", "exe": "C:\\nodejs\\node.exe",
                            "cmd": "node C:\\Users\\dev\\AppData\\Roaming\\npm\\node_modules\\@anthropic-ai"
                                   "\\claude-code\\cli.js"}])
        epid = str(_dead_pid())
        r, calls = self.run_ps("-DryRun", EPID=epid, EXTRA_PROCS=node.replace('"ppid": 0', f'"ppid": {epid}'))
        self.assertEqual((r.returncode, calls), (5, []), r.stdout + r.stderr)
        self.assertIn("SKIPPED - node.exe (pid 4400) runs inside that Editor's process tree", r.stdout)


# ===========================================================================
# loop controllers + campaign-simple
# ===========================================================================
class LoopGuardWiringTests(unittest.TestCase):
    STUB_GUARD = textwrap.dedent("""\
        #!/bin/bash
        code="$(cat "$GUARD_CODE_FILE")"
        echo "unity-ram-guard: measured (code $code)"
        echo "  restart-unity detail line"
        if [ "$code" = "sleep" ]; then sleep 30; fi
        exit "$code"
        """)

    def run_loop_fn(self, codes, mode="current", timeout_sec=1200):
        tmp = Path(tempfile.mkdtemp(prefix="loop-ram-guard-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        stub = tmp / "guard.sh"
        stub.write_text(self.STUB_GUARD, encoding="utf-8")
        fn = _extract(LOOP_SH.read_text(encoding="utf-8"), r"^unity_ram_guard\(\) \{", "\n}\n")
        script = textwrap.dedent(f"""\
            set -u
            notify() {{ printf '%s' "$*" | tr '\\n' '\\t' >> "$CALLS"; echo >> "$CALLS"; }}  # one line per call
            MODE={mode}; LOG_DIR_ABS="$TMPD"; UNITY_RAM_GUARD="$STUB"; UNITY_RAM_GUARD_TIMEOUT_SEC={timeout_sec}
            UNITY_RAM_GUARD_SKIP_NOTIFIED=0; UNITY_RAM_GUARD_PID=""; UNITY_RAM_GUARD_OUT=""
            TASK_TITLE_NOTIF="T1"; TASK_URL_NOTIF="file:///t1.md"; TASK_PROGRESS_NOTIF="1/3"
            """) + fn + textwrap.dedent("""\
            for code in $CODES; do
              printf '%s' "$code" > "$GUARD_CODE_FILE"
              echo "== $code"
              unity_ram_guard
            done
            """)
        env = dict(os.environ, CALLS=str(tmp / "calls"), TMPD=str(tmp), STUB=str(stub), CODES=" ".join(codes),
                   GUARD_CODE_FILE=str(tmp / "code"))
        r = subprocess.run([BASH, "-c", script], capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = (tmp / "calls").read_text(encoding="utf-8").splitlines() if (tmp / "calls").exists() else []
        self.assertEqual(list(tmp.glob("unity-ram-guard-*.out")), [])  # the output file is always removed
        return r.stdout, calls

    def test_exit_code_to_notification(self):
        out, calls = self.run_loop_fn(["0", "1", "2", "3", "4", "5", "5"])
        events = [re.search(r"--event (\S+)", c).group(1) for c in calls]
        self.assertEqual(events, ["UNITY_RAM_RESTART_FAILED", "UNITY_RAM_RESTART", "UNITY_RAM_RESTART",
                                  "UNITY_RAM_RESTART_SKIPPED"])  # a skip is notified once per loop run
        self.assertIn("--task T1 --url file:///t1.md --details measured (code 2) --progress 1/3", calls[0])
        self.assertIn("  unity-ram-guard: measured (code 1)", out)   # streamed, indented
        self.assertIn("    restart-unity detail line", out)
        self.assertIn("Unity RAM guard: exit 1 - the task starts anyway", out)
        self.assertEqual(out.count("Unity RAM guard: restart skipped - the task starts anyway"), 2)

    def test_timeout_and_worktree(self):
        out, calls = self.run_loop_fn(["sleep"], timeout_sec=2)
        self.assertEqual(len(calls), 1)
        self.assertIn("--event UNITY_RAM_GUARD_TIMEOUT", calls[0])
        self.assertIn("TIMED OUT after 2s - stopped it; the task starts anyway", calls[0])
        out, calls = self.run_loop_fn(["3"], mode="worktree")
        self.assertEqual(calls, [])
        self.assertNotIn("measured", out)

    def test_same_exit_code_map_everywhere(self):
        def arms(block, head):  # {label: arm text} of a `case` / `switch` block
            heads = list(re.finditer(head, block, re.M))
            return {m.group(1): block[m.end(): heads[i + 1].start() if i + 1 < len(heads) else len(block)]
                    for i, m in enumerate(heads)}

        sh = _extract(LOOP_SH.read_text(encoding="utf-8"), r"^unity_ram_guard\(\) \{", "\n}\n")
        sh = sh[sh.index('case "$rc" in'):sh.index("\n  esac\n")]
        sh_map = {}
        for label, body in arms(sh, r"^    ([0-9|*]+)\)").items():
            m = re.search(r'--event "(UNITY_RAM_\w+)"', body)
            for c in label.split("|"):
                if m and c != "*":
                    sh_map[int(c)] = m.group(1)
        ps = _extract(LOOP_PS.read_text(encoding="utf-8"), r"^function Invoke-UnityRamGuard \{", "\n}\n")
        ps = ps[ps.index("    switch ($code) {"):]
        ps_map = {}
        for label, body in arms(ps, r"^        (\d+|default) \{").items():
            m = re.search(r'-EventType "(UNITY_RAM_\w+)"', body)
            if m and label != "default":
                ps_map[int(label)] = m.group(1)
        cs = _load_cs()
        self.assertEqual(sh_map, EVENT_BY_CODE)
        self.assertEqual(ps_map, EVENT_BY_CODE)
        self.assertEqual(cs.RAM_GUARD_EVENTS, EVENT_BY_CODE)

    def test_runs_after_pick_before_the_session_starts(self):
        loop = LOOP_SH.read_text(encoding="utf-8")
        main = loop[loop.index('while [ "$i" -lt "$MAX_ITERATIONS" ]; do'):]
        self.assertEqual(main.count("\n  unity_ram_guard\n"), 1)
        self.assertLess(main.index("PICK_RC"), main.index("\n  unity_ram_guard\n"))
        self.assertLess(main.index("\n  build_cli_args\n"), main.index("\n  unity_ram_guard\n"))
        self.assertLess(main.index("\n  unity_ram_guard\n"), main.index("ITER_START=$(date +%s)"))
        self.assertIn("trap 'stop_unity_ram_guard; echo;", loop)
        self.assertLess(loop.index("stop_unity_ram_guard() {"), loop.index("trap 'stop_unity_ram_guard;"))
        core = LOOP_PS.read_text(encoding="utf-8")
        call = "    Invoke-UnityRamGuard -TaskTitle $notifyInfo.Title -TaskUrl $notifyInfo.Url -Progress $taskProgress\n"
        self.assertEqual(core.count(call), 1)
        self.assertLess(core.index("    $notifyInfo = Get-NotifyTaskInfo"), core.index(call))
        self.assertLess(core.index(call), core.index("    $invocation = New-AgentInvocation"))
        # Startup line in both, off in worktree mode.
        self.assertIn('bash "$UNITY_RAM_GUARD" --config', loop)
        self.assertIn("-File $UnityRamGuardScript -Config", core)

    def test_campaign_simple_runs_the_guard_per_task(self):
        cs = _load_cs()
        tmp = Path(tempfile.mkdtemp(prefix="cs-ram-guard-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        scripts = tmp / ".claude" / "scripts"
        scripts.mkdir(parents=True)
        notes, said = [], []
        state = {}
        fake = types.SimpleNamespace(
            repo=types.SimpleNamespace(scripts=scripts, root=tmp), say=said.append,
            state=types.SimpleNamespace(get=lambda k, d=None: state.get(k, d), set=lambda **kw: state.update(kw)),
            notify=lambda event, details: notes.append((event, details)))
        cs.Controller.ram_guard(fake)  # no guard script: nothing happens
        self.assertEqual((notes, said), ([], []))
        guard = scripts / ("unity-ram-guard.ps1" if cs.IS_WINDOWS else "unity-ram-guard.sh")
        for code in (0, 1, 3, 2, 5, 5, 4):
            guard.write_text(f"echo 'unity-ram-guard: line one {code}'\necho '  detail'\nexit {code}\n", encoding="utf-8")
            cs.Controller.ram_guard(fake)
        self.assertEqual(notes, [("UNITY_RAM_RESTART", "line one 3"), ("UNITY_RAM_RESTART_FAILED", "line one 2"),
                                 ("UNITY_RAM_RESTART_SKIPPED", "line one 5"), ("UNITY_RAM_RESTART", "line one 4")])
        self.assertTrue(state.get("ram_skip_notified"))
        src = (SCRIPTS / "campaign-simple.py").read_text(encoding="utf-8")
        execute = _extract(src, r"^    def execute\(self, task_id: str\)", "\n        self.ram_guard()\n")
        self.assertIn('self.set_context(label, "task")', execute)


def _load_cs():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("campaign_simple_ram_guard_test", SCRIPTS / "campaign-simple.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ===========================================================================
# notify.sh / notify.ps1
# ===========================================================================
class RamGuardNotifyTests(unittest.TestCase):
    EVENTS = ("UNITY_RAM_RESTART", "UNITY_RAM_RESTART_FAILED", "UNITY_RAM_RESTART_SKIPPED", "UNITY_RAM_GUARD_TIMEOUT")

    def sh_table(self):
        text = (SCRIPTS / "notify.sh").read_text(encoding="utf-8")
        return {m.group(1): (m.group(2), m.group(3), m.group(4)) for m in re.finditer(
            r'^\s{2}(UNITY_RAM_\w+)\)\n\s+TITLE="([^"]*)"\n\s+DESCRIPTION="([^"]*)"\n\s+COLOR=\$(\w+) ;;', text, re.M)}

    def ps_table(self):
        text = (SCRIPTS / "notify.ps1").read_bytes().decode("utf-8-sig")
        return {m.group(1): (m.group(2), m.group(3), m.group(4)) for m in re.finditer(
            r'^\s{4}"(UNITY_RAM_\w+)" \{\n\s+\$title = "([^"]*)"\n\s+\$description = "([^"]*)"\n\s+\$color = \$(\w+)',
            text, re.M)}

    def test_event_tables_match(self):
        sh, ps = self.sh_table(), self.ps_table()
        self.assertEqual(sorted(sh), sorted(self.EVENTS))
        self.assertEqual(sh, ps)
        self.assertTrue(all(color == "COLOR_WARNING" for _, _, color in sh.values()))

    def dry_sh(self, event, details):
        r = subprocess.run([BASH, str(SCRIPTS / "notify.sh"), "--event", event, "--task", "T", "--details", details,
                            "--project", "P"], capture_output=True, text=True, encoding="utf-8",
                           env=dict(os.environ, NOTIFY_DRY_RUN="1"), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return json.loads(r.stdout)

    def test_layout(self):
        embed = self.dry_sh("UNITY_RAM_RESTART", "Unity Editor (pid 1) holds 12.00 GB\nOK - the new Editor is up")
        self.assertEqual(embed["title"], "P: 🔄 Unity Editor Restarted (RAM limit)")
        self.assertEqual(embed["color"], 15105570)
        self.assertIn("```\nUnity Editor (pid 1) holds 12.00 GB\nOK - the new Editor is up\n```", embed["description"])
        for event in self.EVENTS:
            self.assertFalse(self.dry_sh(event, "x")["title"].startswith("P: ⚠️ Automation Event"), event)

    @unittest.skipUnless(PWSH, "needs PowerShell (pwsh)")
    def test_ps1_layout_matches_bash(self):
        for event in self.EVENTS:
            with self.subTest(event):
                sh = self.dry_sh(event, "line 1\nline 2")
                wrapper = Path(tempfile.mkdtemp(prefix="notify-ram-")) / "w.ps1"
                self.addCleanup(shutil.rmtree, wrapper.parent, ignore_errors=True)
                wrapper.write_text(f"& '{SCRIPTS / 'notify.ps1'}' -Event {event} -Task T -Details \"line 1`nline 2\" "
                                   f"-Project P\nexit 0\n", encoding="utf-8-sig")
                r = subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(wrapper)], capture_output=True,
                                   text=True, encoding="utf-8", env=dict(os.environ, NOTIFY_DRY_RUN="1"), timeout=120)
                self.assertEqual(r.returncode, 0, r.stderr)
                ps = json.loads(r.stdout)["embeds"][0]
                for key in ("title", "color", "description"):
                    self.assertEqual(sh.get(key), ps.get(key), key)


# ===========================================================================
# OAuth refresh race
# ===========================================================================
RESULTS = {
    "refresh": ("Failed to authenticate: OAuth session expired and could not be refreshed", None),
    "refresh-token": ("API Error: oauth TOKEN HAS EXPIRED", None),
    "auth": ("Failed to authenticate. API Error: 401 Invalid authentication credentials", None),
    "quota": ("Your organization has disabled Claude subscription access", None),
    "usage": ("Session limit reached - resets 7pm", None),
    "transient": ("Connection closed mid-response", "api_error"),
    "overloaded": ("API Error: Overloaded", None),
}
EXPECTED_KIND = {"refresh": "auth_refresh", "refresh-token": "auth_refresh", "auth": "auth", "quota": "quota",
                 "usage": "usage", "transient": "transient", "overloaded": "transient"}
REFRESH_REASON = ("OAuth session expired and could not be refreshed - another claude process refreshed the shared "
                  "login first")


class OAuthRefreshRaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="oauth-race-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.logs = {}
        for name, (text, terminal) in RESULTS.items():
            event = {"type": "result", "subtype": "error_during_execution", "is_error": True, "result": text}
            if terminal:
                event["terminal_reason"] = terminal
            path = self.tmp / f"{name}.log"
            path.write_text('{"type":"system","subtype":"init"}\n' + json.dumps(event, separators=(",", ":")) + "\n",
                            encoding="utf-8")
            self.logs[name] = path

    def bash_classify(self):
        loop = LOOP_SH.read_text(encoding="utf-8")
        patterns = "\n".join(re.findall(r"^(?:USAGE_LIMIT_PATTERN|QUOTA_403_PATTERN|AUTH_REFRESH_PATTERN)=.*$", loop, re.M))
        fns = (_extract(loop, r"^claude_failure_class\(\) \{", "\n}\n")
               + _extract(loop, r"^claude_failure_kind\(\) \{", "\n}\n"))
        script = patterns + "\n" + fns + textwrap.dedent("""\
            for log in "$@"; do
              reason="$(claude_failure_class "$log")" && t=1 || t=0
              printf '%s|%s|%s\\n' "$(claude_failure_kind "$log")" "$t" "$reason"
            done
            """)
        names = list(self.logs)
        r = subprocess.run([BASH, "-c", script, "_", *[str(self.logs[n]) for n in names]], capture_output=True,
                           text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return dict(zip(names, [line.split("|", 2) for line in r.stdout.splitlines()]))

    def test_bash_classifier(self):
        got = self.bash_classify()
        self.assertEqual({k: v[0] for k, v in got.items()}, EXPECTED_KIND)
        for name in ("refresh", "refresh-token"):
            self.assertEqual(got[name][1:], ["0", REFRESH_REASON])  # never an open-ended transient retry
        self.assertEqual(got["auth"][1:], ["0", "authentication failure - a retry cannot fix credentials"])
        self.assertEqual(got["transient"][1], "1")

    @unittest.skipUnless(PWSH, "needs PowerShell (pwsh)")
    def test_ps1_classifier_matches_bash(self):
        fn = _extract(LOOP_PS.read_text(encoding="utf-8"), r"^function Get-ClaudeFailureClass \{", "\n}\n")
        script = self.tmp / "classify.ps1"
        script.write_text(fn + "\nforeach ($p in $args) { $v = Get-ClaudeFailureClass -LogPath $p; "
                               "\"$($v.Kind)|$([int]$v.Transient)|$($v.Reason)\" }\n", encoding="utf-8-sig")
        names = list(self.logs)
        r = subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(script),
                            *[str(self.logs[n]) for n in names]], capture_output=True, text=True, encoding="utf-8",
                           timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        ps = dict(zip(names, [line.split("|", 2) for line in r.stdout.splitlines()]))
        sh = self.bash_classify()
        for name in names:
            with self.subTest(name):
                self.assertEqual(ps[name][:2], sh[name][:2])
        self.assertEqual(ps["refresh"][2], REFRESH_REASON)

    def test_retry_paths_in_both_loops(self):
        loop = LOOP_SH.read_text(encoding="utf-8")
        self.assertIn("MAX_AUTH_REFRESH_RETRIES=2\n", loop)
        self.assertIn('--max-auth-refresh-retries) MAX_AUTH_REFRESH_RETRIES="${2:-}"; shift 2 ;;', loop)
        main = loop[loop.index('if [ "$exit_code" -ne 0 ]; then\n    fail_reason='):]
        refresh = main.index('if [ "$fail_kind" = "auth_refresh" ]; then')
        self.assertLess(main.index('if [ "$fail_kind" = "quota" ]; then'), refresh)
        self.assertLess(refresh, main.index('if [ "$fail_transient" -eq 1 ] && [ "$TRANSIENT_API_RETRIES"'))
        self.assertLess(refresh, main.index('if [ "$SELF_HEAL" -eq 1 ] && [ "$fail_kind" != "auth" ]; then'))
        block = main[refresh:main.index("\n    fi\n", refresh)]
        self.assertIn("backoff=$((30 * AUTH_REFRESH_RETRIES))", block)
        self.assertIn('PENDING_RECOVERY_TASK="$CONSUMED_RECOVERY_TASK"\n        continue', block)
        self.assertIn("break", block)
        self.assertIn("  QUOTA_RETRIES=0\n  AUTH_REFRESH_RETRIES=0\n", loop)

        core = LOOP_PS.read_text(encoding="utf-8")
        self.assertIn("[int]$MaxAuthRefreshRetries = 2,", core)
        retry = core.index('$failureClass.Kind -eq "auth_refresh" -and $authRefreshRetries -lt $MaxAuthRefreshRetries')
        stop = core.index('} elseif ($failureClass -and $failureClass.Kind -eq "auth_refresh") {')
        self.assertLess(core.index('$failureClass.Kind -eq "quota" -and $quotaRetries -lt $MaxQuotaRetries'), retry)
        self.assertLess(retry, stop)
        self.assertLess(stop, core.index("$failureClass.Transient -and $transientApiRetries -lt $MaxTransientApiRetries"))
        self.assertIn("    $quotaRetries = 0\n    $authRefreshRetries = 0\n", core)


# ===========================================================================
# print-mode background wait
# ===========================================================================
class PrintBgWaitTests(unittest.TestCase):
    def test_every_agent_session_waits_for_background_subagents(self):
        loop = LOOP_SH.read_text(encoding="utf-8")
        runner = loop[loop.index('  cat > "$runner" <<RUNNER\n'):loop.index("\nRUNNER\n")]
        self.assertIn("\nexport CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0\n", runner)
        self.assertLess(runner.index("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"), runner.index("| claude $CLI_ARGS_Q"))
        inline = loop[loop.index('  if [ "$INLINE" -eq 1 ]; then\n    # Same-window'):]
        self.assertLess(inline.index("export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0"),
                        inline.index('| claude "${CLI_ARGS[@]}"'))
        core = LOOP_PS.read_text(encoding="utf-8")
        template = core[core.index("    $scriptTemplate = @'\n"):]
        template = template[:template.index("\n'@")]
        self.assertIn("\n$env:CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS = '0'\n", template)


if __name__ == "__main__":
    unittest.main()
