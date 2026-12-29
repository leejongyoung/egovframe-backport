import unittest

from tools import catalog, publication, readme_trial


class ReadmeTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patch = (catalog.ROOT / publication.PATCH).read_bytes()
        # 보관본 없이도 실제 패치의 전후 문맥을 Git에 전달한다.
        context = b''.join(line[1:] for line in cls.patch.splitlines(keepends=True) if line.startswith(b' '))
        cls.setup = (b'<repositories>\n<repository>\n<url>https://maven.egovframe.go.kr/maven/</url>\n'
                     b'</repository>\n</repositories>\n')
        cls.original = b'# Runtime\n' + context + cls.setup

    def test_only_one_example_before_requirements_and_no_reapplication(self):
        preview = readme_trial.apply_example(self.original, self.patch)
        before, after = self.original.split('## 요구사항'.encode())
        self.assertTrue(preview.startswith(before + '**eGov 자체 빌드의 소스 JAR 찾기'.encode()))
        self.assertTrue(preview.endswith('## 요구사항'.encode() + after))
        self.assertEqual(preview.count(b'spring-webmvc-6.2.19-egov.2-sources.jar'), 1)
        self.assertEqual(preview.count(self.setup), 1)
        with self.assertRaisesRegex(ValueError, '이미'):
            readme_trial.check_base(readme_trial.MAIN, preview)

    def test_stale_commit_and_changed_source_are_distinct(self):
        with self.assertRaisesRegex(ValueError, '커밋'):
            readme_trial.check_base('0' * 40, self.original)
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            readme_trial.check_base(readme_trial.MAIN, self.original)

    def test_unrelated_file_and_second_patch_rejected(self):
        other = self.patch.replace(b'README.md', b'pom.xml')
        for patch in (other, self.patch + other):
            with self.subTest(size=len(patch)), self.assertRaisesRegex(ValueError, '루트 README'):
                readme_trial.apply_example(self.original, patch)

    def test_same_file_substituted_link_rejected(self):
        changed = self.patch.replace(b'-sources.jar', b'-tests.jar')
        with self.assertRaisesRegex(ValueError, '패치'):
            readme_trial.apply_example(self.original, changed)

    def test_missing_or_repeated_repository_configuration_rejected(self):
        for copies in (0, 2):
            source = self.original.replace(self.setup, self.setup * copies)
            with self.subTest(copies=copies), self.assertRaisesRegex(ValueError, 'Maven'):
                readme_trial.apply_example(source, self.patch)
