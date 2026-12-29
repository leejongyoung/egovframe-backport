import io
import unittest
from contextlib import redirect_stdout

from tools import reconcile


class ReconcileTests(unittest.TestCase):
    def test_text_keeps_release_context_not_citations(self):
        text = """앞 문단에서 언급한 CVE-2026-110879
■ 실행환경 v5.1.0 (beta 2) 적용 방법
* 보안 백포팅으로 해소된 취약점(-egov.2 적용, 1건)
\u00a0 - Micrometer CVE-2026-40984(High) : 참고 CVE-2024-38820
■ 실행환경 v4.3.2 적용 방법
* 보안 백포팅으로 해소된 취약점(-egov.2 적용, 1건)
 - Micrometer CVE-2026-40984(High)
* 의존 라이브러리 버전 변경으로 해소한 취약점(1건)
 - Jackson CVE-2026-110879(Critical)
"""
        rows, _ = reconcile.parse_faq(io.StringIO(text))
        self.assertEqual(rows, {
            ("5.1.0-Beta-2", "CVE-2026-40984"): ("egov.2", "Micrometer", "HIGH"),
            ("4.3.2", "CVE-2026-40984"): ("egov.2", "Micrometer", "HIGH"),
            ("4.3.2", "CVE-2026-110879"): ("dependency", "Jackson", "CRITICAL"),
        })

    def test_conflicting_duplicate_is_not_overwritten(self):
        text = """■ 실행환경 v4.3.2 적용 방법
* 보안 백포팅으로 해소된 취약점(-egov.2 적용, 2건)
 - Micrometer CVE-2026-40984(High)
 - Micrometer CVE-2026-40984(Low)
"""
        with self.assertRaisesRegex(ValueError, "4.3.2 CVE-2026-40984 중복"):
            reconcile.parse_faq(io.StringIO(text))

    def test_resolved_difference_still_requires_review(self):
        notice = reconcile.load_csv("history/official.csv")
        faq = reconcile.load_csv("history/faq.csv")
        del faq["5.1.0-Beta-2", "CVE-2026-40984"]
        with redirect_stdout(io.StringIO()):
            issues = reconcile.compare(notice, faq)
        self.assertTrue(any("5.1.0-Beta-2 CVE-2026-40984" in issue for issue in issues))

    def test_reviewed_cve_is_not_exempt_on_other_release(self):
        notice = reconcile.load_csv("history/official.csv")
        faq = reconcile.load_csv("history/faq.csv")
        key = "4.3.2", "CVE-2026-40984"
        faq[key] = faq[key]._replace(severity="LOW")
        with redirect_stdout(io.StringIO()):
            issues = reconcile.compare(notice, faq)
        self.assertRegex("\n".join(issues), r"4\.3\.2 CVE-2026-40984 .*HIGH.*LOW")


if __name__ == "__main__":
    unittest.main()
