import tempfile
import unittest
from datetime import date
from pathlib import Path

from tools import catalog, triage


# Public Spring records, limited to the ranges relevant to these release lines.
def advisory(cve, day, project, severity, modules, *ranges):
    return {
        "cve": cve, "published": day, "project": project, "severity": severity,
        "advisory": f"https://spring.io/security/{cve.lower()}/", "artifacts": modules,
        "versions": [dict(span, fixes=[]) for span in ranges],
    }


INTEGRATION = "org.springframework.integration:spring-integration-core"
COMMON = advisory(
    "CVE-2026-123882", "2026-12-17", "Spring Integration", "HIGH", [INTEGRATION],
    {"introduced": "6.5.0", "last-affected": "6.5.12"}, {"last-affected": "5.5.23"},
)
NEWER = advisory(
    "CVE-2026-59497", "2026-12-17", "Spring Integration", "HIGH",
    ["org.springframework.integration:spring-integration-http", INTEGRATION],
    {"introduced": "6.5.0", "last-affected": "6.5.12"},
)
BOOT = advisory(
    "CVE-2026-59411", "2026-11-19", "Spring Boot", "CRITICAL",
    ["org.springframework.boot:spring-boot-cloudfoundry"],
    {"introduced": "3.5.0", "last-affected": "3.5.17",
     "artifacts": ["org.springframework.boot:spring-boot-actuator-autoconfigure"]},
)
PRIOR = advisory(
    "CVE-2026-59270", "2026-08-20", "Spring Security", "CRITICAL",
    ["org.springframework.security:spring-security-ldap"],
    {"introduced": "5.8.0", "last-affected": "5.8.27"},
    {"introduced": "6.5.0", "last-affected": "6.5.11"},
)


class TriageTests(unittest.TestCase):
    def test_inclusive_window_and_unique_per_line(self):
        rows = list(triage.review_rows([COMMON, BOOT, NEWER, COMMON], date(2026, 12, 17)))
        self.assertCountEqual([(r["cve"], r["line"], r["queue"]) for r in rows], [
            (COMMON["cve"], "4.3.2", "core"), (COMMON["cve"], "5.1.0-Beta-2", "core"),
            (NEWER["cve"], "4.3.2", "outside"), (NEWER["cve"], "5.1.0-Beta-2", "core"),
        ])
        self.assertEqual({r["comparison"] for r in rows}, {"same"})
        with self.assertRaisesRegex(ValueError, "중복"):
            list(triage.review_rows([COMMON, dict(COMMON, severity="LOW")]))

    def test_official_and_prior_override_only_their_own_lines(self):
        rows = {r["line"]: r for r in triage.review_rows([PRIOR])}
        self.assertEqual((rows["4.3.2"]["queue"], rows["4.3.2"]["reviewed"]), ("prior", catalog.RECHECK))
        self.assertEqual(rows["5.1.0-Beta-2"]["queue"], "listed")
        self.assertEqual(rows["5.1.0-Beta-2"]["official_project"], "Spring Security")
        self.assertEqual({r["match"] for r in rows.values()}, {"core"})
        revised = list(triage.review_rows([dict(PRIOR, versions=[])]))
        self.assertEqual({r["queue"] for r in revised}, {"prior", "listed"})
        self.assertEqual({r["match"] for r in revised}, {"unknown"})

    def test_local_coordinates_replace_instead_of_augmenting_defaults(self):
        row = next(r for r in triage.review_rows([BOOT]) if r["line"] == "5.1.0-Beta-2")
        self.assertEqual(row["modules"], "org.springframework.boot:spring-boot-actuator-autoconfigure")
        self.assertEqual(row["queue"], "optional")
        self.assertEqual(row["comparison"], "same")

    def test_changed_coordinates_cannot_reuse_a_curated_core_decision(self):
        revised = dict(COMMON, artifacts=["org.springframework.security:spring-security-core"])
        for row in triage.review_rows([revised]):
            self.assertEqual(row["reviewed"], catalog.CANDIDATE)
            self.assertEqual(row["match"], "unmapped")
            self.assertEqual(row["queue"], "changed")

    def test_missing_runtime_pin_does_not_borrow_a_curated_version(self):
        mongo = advisory(
            "CVE-2026-41696", "2026-06-09", "Spring Data MongoDB", "MEDIUM",
            ["org.springframework.data:spring-data-mongodb"], {"last-affected": "3.4.19"},
        )
        row = next(r for r in triage.review_rows([mongo]) if r["line"] == "5.1.0-Beta-2")
        self.assertEqual(row["reviewed"], catalog.OUTSIDE)
        self.assertEqual((row["version"], row["queue"], row["comparison"]), ("", "unmapped", "limited"))

    def test_numeric_inclusive_endpoints_and_unsupported_ranges(self):
        def match(version, span):
            return triage.compare(dict(BOOT, versions=[span]), "4.3.2", version, {})[0]
        bounds = {"introduced": "5.3.9.RELEASE", "last-affected": "5.3.10"}
        self.assertEqual(match("5.3.9-egov.1", bounds), "optional")
        self.assertEqual(match("5.3.10-egov.2", bounds), "optional")
        self.assertEqual(match("5.3.10.1", bounds), "outside")
        self.assertEqual(match("5.3.10-RC1", bounds), "unknown")
        self.assertEqual(match("5.3.10", {"introduced": "5.3.9"}), "unknown")
        self.assertEqual(match("5.3.10", {"introduced": "?", "last-affected": "4.0.0"}), "unknown")

    def test_rejects_output_outside_build_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            reviewed = Path(folder) / "prior.csv"
            reviewed.write_text("기존 검토", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "build/"):
                triage.triage(Path(folder) / "input.json", reviewed, date.min)
            self.assertEqual(reviewed.read_text(encoding="utf-8"), "기존 검토")


if __name__ == "__main__":
    unittest.main()
