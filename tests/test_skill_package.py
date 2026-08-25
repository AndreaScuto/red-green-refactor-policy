import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SkillPackageTests(unittest.TestCase):
    def test_frontmatter_is_complete_and_named_correctly(self):
        content = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
        self.assertIsNotNone(match)
        frontmatter = match.group(1)
        self.assertRegex(frontmatter, r"(?m)^name: red-green-refactor-policy$")
        self.assertRegex(frontmatter, r"(?m)^description: \S.+$")
        self.assertNotIn("TODO", content)

    def test_ui_prompt_invokes_the_skill(self):
        metadata = (ROOT / "agents" / "openai.yaml").read_text(encoding="utf-8")
        self.assertIn("$red-green-refactor-policy", metadata)

    def test_documented_resources_exist(self):
        for relative in ("references/evidence-format.md", "scripts/rgr_metrics.py"):
            self.assertTrue((ROOT / relative).is_file(), relative)


if __name__ == "__main__":
    unittest.main()
