import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.sync import BUILD, normalize, sync


def node(**changes):
    fields = {
        "slug": "cve-2024-12345",
        "publishedAt": "February 29, 2024",
        "project": "Spring Example",
        "severity": "medium",
        "affected": '{"versions":[{"last-affected":"1.0.RELEASE"}]}',
    }
    fields.update(changes)
    return {"fields": fields}


def index(*nodes):
    return {"result": {"data": {"cves": {"nodes": list(nodes)}}}}


class SyncTests(unittest.TestCase):
    def test_historical_gaps_and_case_insensitive_duplicate(self):
        rows = normalize(index(node(), node(slug="CVE-2024-12345", severity="MEDIUM"),
                               node(slug="cve-2013-9999", publishedAt="August 2, 2013")))
        self.assertEqual([row["cve"] for row in rows], ["CVE-2013-9999", "CVE-2024-12345"])
        self.assertEqual(rows[0]["published"], "2013-08-02")
        self.assertEqual(rows[1], {
            "cve": "CVE-2024-12345", "published": "2024-02-29", "project": "Spring Example",
            "severity": "MEDIUM", "advisory": "https://spring.io/security/cve-2024-12345/",
            "artifacts": [], "versions": [{"last-affected": "1.0.RELEASE", "fixes": []}],
        })

    def test_range_overrides_and_unfamiliar_metadata_stay_local(self):
        data = {
            "artifacts": ["org.example:old"],
            "versions": [
                {"introduced": "2.0.0", "artifacts": ["org.example:new"], "notes": "미확인",
                 "fixes": [{"version": "2.0.1", "availability": "enterprise"},
                           {"version": "2.0.2", "availability": "oss"}]},
                {"last-affected": "1.5.0", "fixes": []},
            ],
        }
        row, = normalize(index(node(affected=json.dumps(data))))
        self.assertEqual(row["artifacts"], data["artifacts"])
        self.assertEqual(row["versions"], data["versions"])

    def test_conflicting_ranges_for_same_id_are_not_merged(self):
        other = node(affected='{"versions":[{"last-affected":"2.0"}]}')
        with self.assertRaisesRegex(ValueError, "CVE-2024-12345"):
            normalize(index(node(), other))

    def test_malformed_rows_are_not_dropped_or_treated_as_unknown(self):
        for changes in ({"publishedAt": "February 29, 2023"}, {"slug": "cve-2024-12345/other"},
                        {"affected": "{"}, {"affected": "{}"},
                        {"affected": '{"versions":[{"artifacts":"wrong"}]}'},
                        {"affected": '{"versions":[{"fixes":["2.0"]}]}'}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, r"nodes\[1\]"):
                normalize(index(node(), node(**changes)))

    def test_previous_export_survives_invalid_input_and_write_error(self):
        BUILD.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=BUILD) as directory:
            source = Path(directory) / "input.json"
            target = Path(directory) / "output.json"
            source.write_text(json.dumps(index(node())), encoding="utf-8")
            sync(source, target)
            before = target.read_bytes()
            self.assertEqual(json.loads(before)[0]["published"], "2024-02-29")
            for bad in (index(), index(node(project="\ud800"))):
                source.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    sync(source, target)
                self.assertEqual(target.read_bytes(), before)

    def test_rejects_aliases_and_non_build_outputs_before_reading(self):
        source = BUILD / "input.json"
        for target in (source, BUILD / "review.csv", BUILD / ".." / "export.json"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                sync(source, target)
