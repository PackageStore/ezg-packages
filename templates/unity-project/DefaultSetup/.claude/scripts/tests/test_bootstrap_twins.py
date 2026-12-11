"""bootstrap.sh <-> bootstrap.ps1 stay in lockstep.

Both twins print the same numbered steps in the same order ("[n/N] Title"), and the
code-index step runs `codegraph` through the same time-bounded Python runner (it must
never stall bootstrap, which also runs unattended inside the template build). The
runner itself is exercised here: exit code passed through, 124 + the whole process
group gone when it runs too long, 127 for a missing command.

Run from the repo root:
    python3 -m unittest discover -s .claude/scripts/tests -p "test_bootstrap_twins.py" -v
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PWSH = os.environ.get("PWSH") or shutil.which("pwsh") or shutil.which("powershell")
SCRIPTS = Path(__file__).resolve().parents[1]
SH = SCRIPTS / "bootstrap.sh"
PS1 = SCRIPTS / "bootstrap.ps1"
STEP_SH = re.compile(r'^note "\[(\d+)/(\d+)\] ([^"]+)"', re.MULTILINE)
STEP_PS1 = re.compile(r'^Write-Host "\[(\d+)/(\d+)\] ([^"]+)"', re.MULTILINE)


def runner_from_sh() -> str:
    text = SH.read_text(encoding="utf-8")
    return re.search(r"<<'PYEOF'\n(.*?)\nPYEOF\n", text, re.DOTALL).group(1)


def runner_from_ps1() -> str:
    text = PS1.read_text(encoding="utf-8")
    return re.search(r"\$boundedRunner = @'\r?\n(.*?)\r?\n'@", text, re.DOTALL).group(1).replace("\r\n", "\n")


class BootstrapTwinTests(unittest.TestCase):

    def test_same_numbered_steps_in_the_same_order(self):
        sh = STEP_SH.findall(SH.read_text(encoding="utf-8"))
        ps1 = STEP_PS1.findall(PS1.read_text(encoding="utf-8"))
        self.assertTrue(sh)
        self.assertEqual([(n, t, title) for n, t, title in sh], [(n, t, title) for n, t, title in ps1])
        total = len(sh)
        self.assertEqual([int(n) for n, _, _ in sh], list(range(1, total + 1)))
        self.assertEqual({int(t) for _, t, _ in sh}, {total})

    def test_code_index_runner_is_the_same_python_in_both(self):
        code = runner_from_sh()
        self.assertEqual(code, runner_from_ps1())
        self.assertNotIn('"', code, "Windows PowerShell mangles a double quote inside a native argument")
        compile(code, "runner", "exec")

    def run_bounded(self, limit, *cmd):
        return subprocess.run([sys.executable, "-c", runner_from_sh(), str(limit), *cmd],
                              capture_output=True, text=True, timeout=60)

    def test_runner_passes_the_exit_code_through(self):
        self.assertEqual(self.run_bounded(30, sys.executable, "-c", "import sys; sys.exit(3)").returncode, 3)
        self.assertEqual(self.run_bounded(30, sys.executable, "-c", "pass").returncode, 0)

    def test_runner_gives_the_command_no_stdin(self):
        proc = self.run_bounded(30, sys.executable, "-c", "import sys; sys.exit(7 if sys.stdin.read() == '' else 1)")
        self.assertEqual(proc.returncode, 7)

    def test_runner_reports_a_missing_command(self):
        self.assertEqual(self.run_bounded(30, str(SCRIPTS / "no-such-command")).returncode, 127)

    @unittest.skipUnless(PWSH, "needs PowerShell (pwsh)")
    def test_powershell_hands_the_runner_to_python_intact(self):
        """bootstrap.ps1 passes the multi-line runner as one native argument (`& $py -c $boundedRunner ...`)."""
        block = re.search(r"(\$boundedRunner = @'\r?\n.*?\r?\n'@)", PS1.read_text(encoding="utf-8"), re.DOTALL).group(1)
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "runner.ps1"
            script.write_text(block + "\n& $args[0] -c $boundedRunner 30 $args[0] -c 'import sys; sys.exit(5)'\n"
                              "exit $LASTEXITCODE\n", encoding="utf-8")
            proc = subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(script), sys.executable],
                                  capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 5, proc.stdout + proc.stderr)

    @unittest.skipIf(os.name == "nt", "process groups: POSIX")
    def test_runner_stops_the_whole_tree_on_timeout(self):
        marker = f"bootstrap-twin-test-{os.getpid()}"
        child = f"import time; time.sleep(30)  # {marker}"
        parent = ("import subprocess, sys, time\n"
                  f"subprocess.Popen([sys.executable, '-c', {child!r}])\n"
                  "time.sleep(30)\n")
        start = time.monotonic()
        proc = self.run_bounded(1, sys.executable, "-c", parent)
        self.assertEqual(proc.returncode, 124)
        self.assertLess(time.monotonic() - start, 15)
        time.sleep(0.5)
        left = subprocess.run(["pgrep", "-f", marker], capture_output=True, text=True).stdout.split()
        self.assertEqual(left, [], "a grandchild outlived the timeout")


if __name__ == "__main__":
    unittest.main()
