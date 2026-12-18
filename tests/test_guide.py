"""Exercise the offline authoring guide from the CLI and from package metadata."""
from email.message import Message
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tentadown import guide
from tests.support import run_cli


ROOT = Path(__file__).resolve().parents[1]


class GuideTest(unittest.TestCase):
    def test_full_guide_away_from_project_without_pandoc(self):
        with tempfile.TemporaryDirectory() as work:
            (Path(work) / "README.md").write_text("Unrelated course notes", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "tentadown", "guide"],
                cwd=work, capture_output=True, encoding="utf-8",
                env=dict(os.environ, PATH="", PYTHONPATH=str(ROOT / "src")),
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        authoring = readme[readme.index("## Markdown format"):readme.index("## One-time setup")]
        self.assertIn(authoring.strip(), result.stdout)
        self.assertIn("tentadown check exam.md", result.stdout)
        self.assertIn("tentadown export exam.md", result.stdout)
        self.assertNotIn("uv tool install", result.stdout)

    def test_question_topics_include_the_example_and_shared_rules(self):
        for topic in ("document", "acknowledgement", "numeric", "text-entry", "true-false",
                      "multiple-choice", "multiple-response", "short-text", "essay", "code"):
            with self.subTest(topic=topic):
                result = run_cli("guide", topic)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("." + topic, result.stdout)
                self.assertNotIn("### Author-only notes", result.stdout)
                if topic.startswith("multiple-"):
                    self.assertIn("- [x]", result.stdout)
                    self.assertIn("{{answer}}", result.stdout)
                if topic in ("short-text", "essay", "code"):
                    self.assertIn("{{answer}}", result.stdout)

    def test_general_topics(self):
        for topic, example in {
            "header": "total-points:",
            "resources": "handouts/formulas.pdf",
            "sections": "# Getting around",
            "instructions": 'instruction="Select one alternative."',
            "languages": '::: {lang="sv-SE"}',
            "formatting": "{.underline}",
            "pictures": "figures/city-map.png",
            "math": "$$",
            "author-only": "```author-only",
        }.items():
            with self.subTest(topic=topic):
                self.assertIn(example, guide.guide_text(topic))

    def test_package_description_when_installed(self):
        info = Message()
        info.set_payload("## Markdown format\n#### Numeric answers\nPackaged text\n## One-time setup")
        with patch.object(guide, "__file__", str(ROOT / "site-packages/tentadown/guide.py")), \
                patch.object(guide, "metadata", return_value=info):
            self.assertIn("Packaged text", guide.guide_text("numeric"))
            info["Description"] = info.get_payload().replace("Packaged text", "Updated text")
            self.assertIn("Updated text", guide.guide_text("numeric"))

    def test_help_and_unknown_topic(self):
        self.assertIn("guide", run_cli("--help").stdout)
        self.assertIn("formatting", run_cli("guide", "--help").stdout)
        result = run_cli("guide", "unknown")
        self.assertEqual(result.returncode, 2)
        self.assertIn("numeric", result.stderr)
        self.assertEqual(result.stdout, "")
