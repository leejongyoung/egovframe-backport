import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import advisory_evidence as evidence, catalog, sync


CVE = "CVE-2026-123882"
CORE = "org.springframework.integration:spring-integration-core"
HTTP = "org.springframework.integration:spring-integration-http"


def spring_record():
    # Only the reviewed lines and the published OSS fixes needed for this comparison.
    return {
        "cve": CVE, "published": "2026-12-17", "severity": "HIGH", "project": "Spring Integration",
        "advisory": f"https://spring.io/security/{CVE.lower()}/", "artifacts": [CORE],
        "versions": [
            {"last-affected": "5.5.23", "fixes": [{"version": "5.5.24", "availability": "enterprise"}]},
            {"introduced": "6.5.0", "last-affected": "6.5.12",
             "fixes": [{"version": "6.5.13", "availability": "enterprise"}]},
            *({"introduced": start, "last-affected": end, "fixes": [{"version": fix, "availability": "oss"}]}
              for start, end, fix in [("7.0.0", "7.0.8", "7.0.9"), ("7.1.0", "7.1.3", "7.1.4"),
                                      ("7.2.0", "7.2.0", "7.2.1")]),
        ],
    }


class AdvisoryEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = {row["cve"]: row for row in catalog.select(catalog.load()[1], "core")}

    def test_report_keeps_missing_core_ids_and_ignores_unreviewed_input(self):
        record = spring_record()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "spring.json"
            source.write_text(json.dumps([record, record, {"cve": "CVE-2026-59411"}]), encoding="utf-8")
            report = evidence.report(source)
            self.assertEqual(report["input_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
        by_id = {item["cve"]: item for item in report["records"]}
        self.assertEqual(set(by_id), self.ledger.keys())
        self.assertEqual(by_id[CVE]["comparison"], "same")
        self.assertEqual(by_id["CVE-2026-59497"]["comparison"], "missing")
        self.assertNotIn("spring", by_id["CVE-2026-59497"])
        self.assertNotIn("revisions", by_id[CVE])

    def test_fix_only_revision_is_visible_without_changing_the_other_line(self):
        row = spring_record()
        row["versions"][0]["fixes"][0]["version"] = "5.5.25"
        result = evidence.reconcile(self.ledger[CVE], row)
        self.assertEqual(result["differences"], {
            "fixes_43": {"ledger": ["5.5.24 (enterprise)"], "spring": ["5.5.25 (enterprise)"]},
        })
        self.assertEqual(result["spring"]["fixes_51"], ["6.5.13 (enterprise)"])

    def test_availability_and_interval_coordinates_are_independent_from_defaults(self):
        row = spring_record()
        row["versions"][1]["artifacts"] = [HTTP]
        row["versions"][1]["fixes"][0]["availability"] = "oss"
        result = evidence.reconcile(self.ledger[CVE], row)
        self.assertEqual(set(result["differences"]), {"modules_51", "fixes_51", "oss_fixes"})
        self.assertEqual(result["spring"]["modules_51"], [HTTP])
        self.assertEqual(result["spring"]["modules_43"], [CORE])
        self.assertIn("6.5.13", result["spring"]["oss_fixes"])

    def test_incomplete_fixes_or_ranges_are_not_asserted_as_removals(self):
        for versions, affected in [([], "versions"), ([{"last-affected": "?"}], "versions"),
                                   ([{"last-affected": "5.5.23", "fixes": [{"version": "5.5.24"}]},
                                     *spring_record()["versions"][1:]], "fixes_43")]:
            with self.subTest(versions=versions):
                result = evidence.reconcile(self.ledger[CVE], dict(spring_record(), versions=versions))
                self.assertEqual(result["comparison"], "limited")
                self.assertIn(affected, result["limited"])
                self.assertFalse(result["differences"])

    def test_previously_outside_line_is_compared_but_not_reclassified(self):
        ledger = self.ledger["CVE-2026-59497"]
        row = dict(spring_record(), cve=ledger["cve"], advisory=ledger["advisory"], artifacts=[HTTP, CORE])
        result = evidence.reconcile(ledger, row)
        self.assertEqual(result["lines"]["4.3.2"]["decision"], catalog.OUTSIDE)
        self.assertEqual(set(result["differences"]), {"modules_43", "range_43", "fixes_43"})

    def test_snapshot_revisions_distinguish_order_absence_and_out_of_line_changes(self):
        old, latest = spring_record(), spring_record()
        latest["versions"].reverse()
        self.assertEqual(evidence.revisions(old, latest), {})
        self.assertEqual(evidence.revisions(old, None), {"present": {"before": True, "after": False}})
        latest["versions"][0]["last-affected"] = "7.2.1"
        self.assertEqual(evidence.reconcile(self.ledger[CVE], latest)["comparison"], "same")
        self.assertEqual(set(evidence.revisions(old, latest)), {"versions"})

    def test_invalid_input_cannot_replace_output_or_previous_snapshot(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(sync, "BUILD", Path(directory).resolve()):
            source, output = Path(directory) / "spring.json", Path(directory) / "previous.json"
            output.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "입력과 출력"):
                evidence.generate(source, output, output)
            row = spring_record()
            for invalid in ([dict(row, advisory="https://example.org/")], [row, dict(row, severity="LOW")],
                            [dict(row, versions=[{"fixes": {}}])]):
                with self.subTest(invalid=invalid):
                    source.write_text(json.dumps(invalid), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        evidence.generate(source, output)
                    self.assertEqual(output.read_text(encoding="utf-8"), "[]")


if __name__ == "__main__":
    unittest.main()
