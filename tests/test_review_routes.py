import unittest
from collections import Counter

from tools import catalog, review_coverage, review_routes, support_calendar


class ReviewRouteTests(unittest.TestCase):
    def setUp(self):
        self.project = 'Spring Framework'
        versions, self.schedules = support_calendar.managed(catalog.ROOT)
        states = {line: Counter() for line in catalog.LINES}
        self.rows = {}
        for values in review_coverage.coverage_rows(catalog.ROOT, states, detailed=True):
            row = dict(zip(review_coverage.FIELDS, values, strict=True))
            if row['cve'] == 'CVE-2026-59451':
                self.rows[row['line']] = dict(row, comparison='same')
        modules = {'org.springframework:spring-webmvc', 'org.springframework:spring-webflux'}
        self.center = {(line, self.project): (versions[line, self.project], modules) for line in catalog.LINES}
        self.public = {('4.1.3', self.project): ('7.0.11', modules), ('4.1.4', self.project): ('7.0.12', modules)}

    def classify(self, row):
        routes, details = review_routes.classify(row, self.center, self.public, self.schedules)
        fields = review_routes.FIELDS[len(review_routes.ORIGIN):-2]
        return routes, dict(zip(fields, details, strict=True))

    def test_shared_advisory_cannot_borrow_other_lines_subscription_or_managed_version(self):
        old, beta = self.rows['4.3.2'], self.rows['5.1.0-Beta-2']
        for row in (old, beta):
            routes, details = self.classify(row)
            self.assertEqual(routes, '4.1.4')
            self.assertEqual(details['boot_4.1.3_comparison'], 'earlier')
            self.assertEqual(details['enterprise_source_access'], 'restricted-unverified')
        with self.assertRaisesRegex(ValueError, '동일 계열'):
            self.classify(dict(old, fixes=beta['fixes']))
        with self.assertRaisesRegex(ValueError, '센터 BOM'):
            self.classify(dict(beta, coordinates=old['coordinates']))

    def test_exact_release_without_second_module_is_not_a_route(self):
        self.public['4.1.4', self.project] = '7.0.12', {'org.springframework:spring-webmvc'}
        routes, details = self.classify(self.rows['4.3.2'])
        self.assertEqual(routes, '')
        self.assertEqual(details['boot_4.1.4_comparison'], 'exact')
        self.assertEqual(details['boot_4.1.4_missing_modules'], 'org.springframework:spring-webflux')

    def test_exact_version_does_not_extend_support_or_override_incomplete_evidence(self):
        row = self.rows['4.3.2']
        for key in (('Spring Boot', '4.1.x'), (self.project, '7.0.x')):
            with self.subTest(key=key):
                schedule = self.schedules[key]
                self.schedules[key] = dict(schedule, oss_end=review_routes.AS_OF.strftime('%Y-%m'), oss_date='-')
                self.assertEqual(self.classify(row)[0], '')
                self.schedules[key] = schedule
        with self.assertRaisesRegex(ValueError, '공개 목록'):
            self.classify(dict(row, comparison='limited'))

    def test_patch_order_is_numeric_and_only_within_listed_minor(self):
        compare = review_routes.compare_public
        self.assertEqual(compare('7.0.10', ['7.1.3', '7.0.9']), 'later')
        self.assertEqual(compare('7.0.9', ['7.0.10']), 'earlier')
        self.assertEqual(compare('7.2.1', ['7.1.3', '7.0.9']), 'unlisted-series')
