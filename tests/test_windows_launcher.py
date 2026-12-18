import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == "nt", "Windows Task Scheduler is available only on Windows")
class WindowsLauncherTests(unittest.TestCase):
    def test_builds_action_for_a_script_path_with_spaces(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "task with spaces.ps1"
            script.write_text("exit 0\n", encoding="utf-8")
            env = dict(os.environ, LOCALAPPDATA=directory, RSVINA_TEST_TASK=str(script),
                       RSVINA_TEST_SETUP=str(ROOT / "scripts" / "scheduled_action.ps1"))
            command = '''
                $ErrorActionPreference = 'Stop'
                [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
                $first = & $env:RSVINA_TEST_SETUP -ScriptPath $env:RSVINA_TEST_TASK
                $second = & $env:RSVINA_TEST_SETUP -ScriptPath $env:RSVINA_TEST_TASK
                if ($first.Execute -ne $second.Execute) { throw 'Launcher path changed' }
                $first | Select-Object Execute, Arguments | ConvertTo-Json -Compress
            '''
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                 "-Command", command], check=False, env=env, cwd=directory, capture_output=True, text=True,
                encoding="utf-8", timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            action = json.loads(result.stdout)
            launcher = Path(action["Execute"])
            self.assertEqual(launcher.parent, Path(directory) / "RSVINA")
            self.assertTrue(launcher.is_file())
            self.assertEqual(action["Arguments"], f'"{script}"')
