import unittest

from tools import origins, phase2


class SharedModuleTests(unittest.TestCase):
    def setUp(self):
        self.key = ('org.springframework.ai', 'spring-ai-model', '1.1.8-egov.1')
        releases = phase2.ROOT / 'artifacts/releases.csv'
        self.commits = {r['tag']: r['commit'] for r in phase2.rows(releases, ('tag', 'commit', 'sha256'))}
        self.modules = {self.key: {'v5.1.0-Beta', 'v5.1.0-Beta-2'}}

    def row(self, tag):
        return dict(zip(phase2.GAV, self.key), tag=tag, runtime_commit=self.commits[tag],
                    root_modules='33', root_java='17', root_release='17', root_compiler_plugin='3.16.0',
                    root_output_timestamp='absent', source_embedded_pom='present', build_jdk_spec='17')

    def test_different_runtime_commits_share_one_observation(self):
        rows = [self.row('v5.1.0-Beta-2'), self.row('v5.1.0-Beta')]
        result = origins.by_module(rows, self.modules, self.commits)
        self.assertEqual(result[self.key]['source_embedded_pom'], 'present')
        self.assertNotIn('runtime_commit', result[self.key])

    def test_disagreement_even_in_omitted_metadata(self):
        rows = [self.row('v5.1.0-Beta'), self.row('v5.1.0-Beta-2')]
        rows[1]['build_jdk_spec'] = '21'
        with self.assertRaisesRegex(ValueError, '모듈 근거 불일치'):
            origins.by_module(rows, self.modules, self.commits)

    def test_duplicate_cannot_replace_other_tag(self):
        with self.assertRaisesRegex(ValueError, '중복 태그'):
            origins.by_module([self.row('v5.1.0-Beta'), self.row('v5.1.0-Beta')], self.modules, self.commits)

    def test_missing_shared_tag(self):
        with self.assertRaisesRegex(ValueError, '태그별 근거 누락'):
            origins.by_module([self.row('v5.1.0-Beta-2')], self.modules, self.commits)
