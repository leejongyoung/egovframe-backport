import unittest
from unittest.mock import patch

from tools import runtime_watch as watch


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
        head = {'sha': '1' * 40, 'commit': {'tree': {'sha': watch.TREE}}}
        data = {'': {'default_branch': 'main'}, '/branches/main': {'name': 'main', 'commit': head},
                '/tags?per_page=100': [{'name': tag, 'commit': {'sha': '2' * 40}}
                                       for tag in watch.OBSERVED | {'vNext'}],
                '/releases?per_page=100': [{'tag_name': tag, 'published_at': '2026-11-17T08:54:43Z'}
                                           for tag in watch.OBSERVED]}
        with patch.object(watch, 'get', data.__getitem__):
            result = watch.observe()
        drift = result['drift']
        self.assertTrue(drift['commit_changed'])
        self.assertFalse(drift['tree_changed'])
        self.assertTrue(drift['beta_tag_moved'])
        self.assertEqual(drift['added_tags'], ['vNext'])
        self.assertEqual(drift['added_releases'], [])
        self.assertFalse(any(result['changes'].values()))

    def test_incomplete_responses_cannot_look_like_deletions(self):
        with patch.object(watch, 'get', return_value={'sha': watch.TREE, 'tree': [], 'truncated': True}):
            with self.assertRaisesRegex(ValueError, '잘림'):
                watch.files(watch.TREE)
        with patch.object(watch, 'get', return_value=[{}] * 100):
            with self.assertRaisesRegex(ValueError, '한 페이지'):
                watch.listing('tags')
