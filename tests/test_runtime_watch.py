import unittest
from unittest.mock import patch

from tools import runtime_watch as watch


def api_data(*, branches=watch.BRANCHES, tags=watch.TAGS, releases=watch.TAGS, prereleases=(), latest=watch.BETA):
    head = {'sha': branches['main'], 'commit': {'tree': {'sha': watch.TREE}}}
    return {'': {'default_branch': 'main'}, '/branches/main': {'name': 'main', 'commit': head},
            '/branches?per_page=100': [{'name': key, 'commit': {'sha': value}} for key, value in branches.items()],
            '/tags?per_page=100': [{'name': key, 'commit': {'sha': value}} for key, value in tags.items()],
            '/releases?per_page=100': [{'tag_name': key, 'published_at': '2026-11-17T08:54:43Z',
                                        'prerelease': key in prereleases, 'draft': False} for key in releases],
            '/releases/latest': {'tag_name': latest},
            **{f'/git/commits/{tags[tag]}': {'sha': tags[tag], 'tree': {'sha': watch.TREE}}
               for tag in watch.BUILD_TAGS if tag in tags}}


class RuntimeWatchTest(unittest.TestCase):
    def test_deleted_module_and_mode_only_change_survive_tree_comparison(self):
        before = {'Old/api/pom.xml': ('100644', 'a'), 'Old/api/README.md': ('100644', 'b'),
                  'pom.xml': ('100644', 'c'), 'build.sh': ('100644', 'd')}
        after = {'New/api/pom.xml': ('100644', 'a'), 'New/api/README.md': ('100644', 'b'),
                 'pom.xml': ('100644', 'e'), 'build.sh': ('100755', 'd'), 'NOTICE': ('100644', 'f')}
        result = watch.changes(before, after)
        self.assertEqual(result['modules'], ['New/api', 'Old/api'])
        self.assertEqual(result['documents'], ['NOTICE', 'New/api/README.md', 'Old/api/README.md'])
        self.assertEqual(result['poms'], ['New/api/pom.xml', 'Old/api/pom.xml', 'pom.xml'])
        self.assertEqual(result['modified'], ['build.sh', 'pom.xml'])
        self.assertEqual(result['removed'], ['Old/api/README.md', 'Old/api/pom.xml'])

    def test_new_commit_same_tree_and_unreleased_tag_are_separate_signals(self):
        data = api_data(branches=watch.BRANCHES | {'main': '1' * 40},
                        tags=watch.TAGS | {watch.BETA: '2' * 40, 'vNext': '3' * 40})
        with patch.object(watch, 'get', data.__getitem__):
            result = watch.observe()
        drift = result['drift']
        self.assertTrue(drift['commit_changed'])
        self.assertFalse(drift['tree_changed'])
        self.assertTrue(drift['beta_tag_moved'])
        self.assertEqual(drift['added_tags'], ['vNext'])
        self.assertEqual(drift['added_releases'], [])
        self.assertFalse(any(result['changes'].values()))

    def test_missing_tag_and_distinct_beta_trees(self):
        tags = watch.TAGS.copy()
        del tags['v4.3.2-Final']
        data = api_data(tags=tags)
        data[f"/git/commits/{tags['v5.1.0-Beta']}"]['tree']['sha'] = 'a' * 40
        with patch.object(watch, 'get', data.__getitem__):
            result = watch.observe()
        sources = result['build_sources']
        self.assertNotIn('v4.3.2-Final', sources)
        self.assertEqual(result['drift']['missing_tags'], ['v4.3.2-Final'])
        self.assertFalse(sources['v5.1.0-Beta']['same_head_tree'])
        self.assertTrue(sources[watch.BETA]['same_head_tree'])
        self.assertFalse(sources[watch.BETA]['same_head_commit'])

    def test_wrong_commit_with_matching_tree_cannot_identify_tag(self):
        data = api_data()
        data[f'/git/commits/{watch.BETA_COMMIT}']['sha'] = watch.MAIN
        with patch.object(watch, 'get', data.__getitem__), self.assertRaisesRegex(ValueError, '커밋 응답'):
            watch.observe()

    def test_archived_main_cannot_replace_beta2_even_with_same_tree(self):
        with patch.object(watch, 'BUILD_TAGS', (watch.BETA,)), \
                patch.object(watch.subprocess, 'check_output', return_value=f'{watch.MAIN} {watch.TREE}'.encode()), \
                self.assertRaisesRegex(ValueError, '보관 커밋'):
            watch.archived_sources('objects.git', {})

    def test_branch_changes_detected_without_main_or_tag_changes(self):
        branches = watch.BRANCHES | {'5.1.x': '1' * 40, '5.2.x': '2' * 40, 'dependabot/maven/update': '3' * 40}
        del branches['4.3.x']
        data = api_data(branches=branches)
        with patch.object(watch, 'get', data.__getitem__):
            result = watch.observe()
        self.assertEqual(result['drift']['moved_branches'], ['5.1.x'])
        self.assertEqual(result['drift']['added_branches'], ['5.2.x'])
        self.assertEqual(result['drift']['missing_branches'], ['4.3.x'])
        self.assertIn('dependabot/maven/update', result['branches'])
        self.assertFalse(result['drift']['commit_changed'])

    def test_retargeted_final_is_not_a_new_release_or_a_missing_tag(self):
        data = api_data(tags=watch.TAGS | {'v4.3.0-Final': 'a' * 40})
        with patch.object(watch, 'get', data.__getitem__):
            drift = watch.observe()['drift']
        self.assertEqual({key: value for key, value in drift.items() if value},
                         {'moved_tags': ['v4.3.0-Final']})

    def test_latest_and_prerelease_can_change_without_new_names(self):
        data = api_data(latest='v5.0.2-Final', prereleases={watch.BETA})
        with patch.object(watch, 'get', data.__getitem__):
            result = watch.observe()
        self.assertTrue(result['drift']['latest_release_changed'])
        self.assertEqual(result['drift']['prerelease_changed'], [watch.BETA])
        self.assertEqual(result['drift']['added_releases'], [])
        self.assertEqual(result['final_5_1']['paired'], [])

    def test_final_requires_matching_tag_and_non_prerelease_not_latest_or_beta(self):
        paired, tag_only, release_only, pre = [f'v5.1.{i}-Final' for i in range(4)]
        tags = watch.TAGS | dict.fromkeys([paired, tag_only, pre, 'v5.10.0-Final'], 'a' * 40)
        data = api_data(tags=tags, releases=watch.TAGS.keys() | {paired, release_only, pre, 'v5.10.0-Final'},
                        prereleases={pre})
        with patch.object(watch, 'get', data.__getitem__):
            result = watch.observe()
        self.assertEqual(result['final_5_1'], {'tags': [paired, tag_only, pre],
                                              'releases': [paired, release_only, pre], 'paired': [paired]})
        self.assertFalse(result['drift']['latest_release_changed'])

    def test_inconsistent_snapshots_are_not_reported_as_drift(self):
        race = api_data()
        race['/branches/main']['commit']['sha'] = '1' * 40
        for data in (race, api_data(latest='vNext'), api_data(prereleases={watch.BETA})):
            with patch.object(watch, 'get', data.__getitem__), self.assertRaisesRegex(ValueError, '불일치'):
                watch.observe()

    def test_draft_or_ambiguous_flag_cannot_be_counted_as_a_published_final(self):
        for field, bad_value in [('draft', True), ('prerelease', 'false')]:
            data = api_data(releases=['v5.1.0-Final'])
            data['/releases?per_page=100'][0][field] = bad_value
            with patch.object(watch, 'get', data.__getitem__), self.assertRaisesRegex(ValueError, '상태'):
                watch.listing('releases')

    def test_incomplete_responses_cannot_look_like_deletions(self):
        with patch.object(watch, 'get', return_value={'sha': watch.TREE, 'tree': [], 'truncated': True}):
            with self.assertRaisesRegex(ValueError, '잘림'):
                watch.files(watch.TREE)
        with patch.object(watch, 'get', return_value=[{}] * 100):
            with self.assertRaisesRegex(ValueError, '한 페이지'):
                watch.listing('tags')
