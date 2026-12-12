import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ComposeEmailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("docker") or subprocess.run(
            ["docker", "compose", "version"], capture_output=True
        ).returncode:
            raise unittest.SkipTest("requires Docker Compose v2 (no daemon needed)")

    def render(self, settings=""):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            for name in ("compose.yaml", "compose.override.yaml", "compose.email.yaml"):
                shutil.copyfile(ROOT / name, project / name)
            (project / ".env").write_text("TELEGRAM_CHAT_ID=123\n" + settings)
            result = subprocess.check_output(
                ["docker", "compose", "config", "--format", "json"], cwd=project,
                env={"PATH": os.environ["PATH"], "HOME": str(Path.home())}, text=True,
            )
            return json.loads(result)

    def test_default_does_not_mount_mail_secrets(self):
        report = self.render()["services"]["market-report"]
        self.assertEqual(report["environment"]["EMAIL_ENABLED"], "false")
        self.assertEqual([item["source"] for item in report["secrets"]], ["telegram_bot_token"])

    def test_dotenv_can_enable_mail_with_existing_secret_files(self):
        config = self.render(
            "COMPOSE_FILE=compose.yaml:compose.override.yaml:compose.email.yaml\nEMAIL_ENABLED=true\n"
        )
        report = config["services"]["market-report"]
        self.assertEqual(report["environment"]["EMAIL_ENABLED"], "true")
        mounts = {
            str(Path("/run/secrets") / item.get("target", item["source"])): item["source"]
            for item in report["secrets"]
        }
        expected = {"SMTP_PASSWORD_FILE": "smtp_password", "EMAIL_RECIPIENTS_FILE": "email_recipients.json"}
        for var, filename in expected.items():
            source = config["secrets"][mounts[report["environment"][var]]]
            self.assertEqual(Path(source["file"]).parts[-2:], ("secrets", filename))
