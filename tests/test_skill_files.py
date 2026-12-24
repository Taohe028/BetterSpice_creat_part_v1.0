from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class SkillFileTests(unittest.TestCase):
    def test_frontmatter_and_version(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        self.assertIn("name: betterspice-create-part-v1-0", text)
        self.assertIn("v1.2", text)
        self.assertIn("3:00", text)
        self.assertIn("eeworld", text)
        self.assertIn("fastpath.py", text)

    def test_reference_links_exist(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for rel in sorted(set(re.findall(r"`(references/[^`]+?)`", text))):
            self.assertTrue((ROOT / rel).exists(), rel)
        for rel in sorted(set(re.findall(r"`(scripts/[^`]+?)`", text))):
            self.assertTrue((ROOT / rel).exists(), rel)

    def test_python_files_compile(self):
        for path in list((ROOT / "scripts").glob("*.py")) + list((ROOT / "tests").glob("*.py")):
            with self.subTest(path=path.name):
                subprocess.run([sys.executable, "-m", "py_compile", str(path)], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    def test_changelog_and_readme(self):
        self.assertTrue((ROOT / "CHANGELOG.md").exists())
        self.assertIn("v1.2", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        # README lives in the source-distribution folder; the installed skill may
        # not include it, so only check it when present next to the skill.
        readme_candidates = [ROOT / "README.md", ROOT.parents[2] / "BetterSpice_creat_part_v1.0" / "README.md"]
        readme = next((p for p in readme_candidates if p.exists()), None)
        if readme:
            text = readme.read_text(encoding="utf-8")
            self.assertIn("v1.2", text)
            self.assertIn("fastpath", text)

    def test_no_stale_mandatory_pdf_or_subagent_wording(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("每一页都要", text)
        self.assertNotIn("交付前：子 agent 独立终检（**必须**）", text)
        # v1.2 must keep the fast review risk-gated rather than always on.
        self.assertIn("requires_quick_review", text)


if __name__ == "__main__":
    unittest.main()
