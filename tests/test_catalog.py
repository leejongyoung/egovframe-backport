import csv
import shutil
import tempfile
import unittest
from pathlib import Path

from tools import catalog


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.current, cls.prior = catalog.load()

    def test_same_id_can_be_listed_on_one_line_and_pending_on_the_other(self):
        # The portal lists this Security fix only for 5.1; a global exclusion loses the 4.3 review.
        cve = "CVE-2026-59270"
        def pending(line):
            return {r["cve"] for r in catalog.select(self.prior, "prior", line)}
        self.assertIn(cve, pending("4.3.2"))
        self.assertNotIn(cve, pending("5.1.0-Beta-2"))

    def test_distinct_ids_and_generation_specific_module(self):
        high = [r["cve"] for r in catalog.select(self.current, "core", severity="HIGH")]
        self.assertEqual(high.count("CVE-2026-123897"), 1)
        self.assertIn("CVE-2026-59497", high)
        older = {r["cve"] for r in catalog.select(self.current, "core", "4.3.2", "HIGH")}
        self.assertNotIn("CVE-2026-59497", older)

    def test_optional_components_are_not_core_backports(self):
        cve = "CVE-2026-59484"
        self.assertIn(cve, {r["cve"] for r in catalog.select(self.current, "current", "4.3.2", "CRITICAL")})
        self.assertNotIn(cve, {r["cve"] for r in catalog.select(self.current, "core")})

    def altered_catalog(self, name, rows):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for folder in ("advisories", "compatibility", "history"):
            (root / folder).mkdir()
            for src in (catalog.ROOT / folder).glob("*.csv"):
                if src.name != name:
                    shutil.copyfile(src, root / folder / src.name)
        with (root / "advisories" / name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=catalog.ADVISORY_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        return root

    def test_cross_window_duplicate_is_not_counted_twice(self):
        root = self.altered_catalog("prior.csv", [*self.prior, self.current[0]])
        with self.assertRaisesRegex(ValueError, "prior.csv:.*권고 중복"):
            catalog.load(root)

    def test_history_cannot_be_overridden_by_a_review_decision(self):
        rows = [dict(r, decision_51=catalog.RECHECK) if r["cve"] == "CVE-2026-59270" else r for r in self.prior]
        root = self.altered_catalog("prior.csv", rows)
        with self.assertRaisesRegex(ValueError, "prior.csv:.*공식 조치 기록 불일치"):
            catalog.load(root)

    def test_other_product_module_cannot_justify_a_core_candidate(self):
        wrong = "org.springframework.security:spring-security-core"
        rows = [dict(r, modules_43=wrong) if r["cve"] == "CVE-2026-123897" else r for r in self.current]
        root = self.altered_catalog("egov.3.csv", rows)
        with self.assertRaisesRegex(ValueError, "egov.3.csv:.*BOM에 없는 모듈"):
            catalog.load(root)


if __name__ == "__main__":
    unittest.main()
