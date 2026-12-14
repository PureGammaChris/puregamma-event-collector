import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == "posix", "deployment requires a POSIX shell")
class DeployTests(unittest.TestCase):
    def deploy(self, ready_on):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "scripts").mkdir()
            shutil.copyfile(ROOT / "scripts/deploy.sh", project / "scripts/deploy.sh")
            (project / ".env").write_text("TELEGRAM_CHAT_ID=123\n")
            (project / "secrets").mkdir()
            (project / "secrets/telegram_bot_token").write_text("fixture")
            commands = project / "bin"
            commands.mkdir()
            for name, body in {
                "docker": 'echo "$*" >> docker.calls',
                "curl": 'echo "$*" >> probes\n[ "$(wc -l < probes)" -eq "$READY_ON" ] || exit 7',
                "sleep": "echo wait >> waits",
            }.items():
                executable = commands / name
                executable.write_text("#!/bin/sh\n" + body + "\n")
                executable.chmod(0o700)
            result = subprocess.run(
                ["sh", "scripts/deploy.sh"], cwd=project, capture_output=True, text=True,
                env={"PATH": f"{commands}:{os.environ['PATH']}", "READY_ON": str(ready_on)},
                timeout=10,
            )
            probes = (project / "probes").read_text().splitlines()
            waits = project / "waits"
            self.assertIn("compose logs --tail=20 collector", (project / "docker.calls").read_text())
            return result, len(probes), len(waits.read_text().splitlines()) if waits.exists() else 0

    def test_unreachable_collector_fails_even_when_logs_succeed(self):
        result, attempts, waits = self.deploy(ready_on=0)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("/status", result.stderr)
        self.assertEqual((attempts, waits), (6, 5))

    def test_ready_collector_stops_polling(self):
        for ready_on in (1, 6):
            with self.subTest(ready_on=ready_on):
                result, attempts, waits = self.deploy(ready_on)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((attempts, waits), (ready_on, ready_on - 1))
