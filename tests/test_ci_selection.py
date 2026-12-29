import unittest

from tools import ci_selection as selection


def change(path, modes=b'100644 100644', status=b'M'):
    return b':' + modes + b' ' + b'a' * 40 + b' ' + b'b' * 40 + b' ' + status + b'\0' + path + b'\0'


class CiSelectionTests(unittest.TestCase):
    def test_only_regular_documents_in_known_locations_can_skip(self):
        raw = (change(b'README.md') + change(b'contribution/brief.ko.md', b'000000 100644', b'A')
               + change(b'verification/runtime/controls/batch-close/README.md', b'100644 000000', b'D'))
        self.assertTrue(selection.docs_only(raw, '3'))
        for path in (b'verification/src/test/resources/example.md', b'verification/database/src/README.md',
                     b'new/README.md', b'verification/unknown/README.md', b'verification/jdks.csv',
                     b'tools/ci_selection.py', b'.github/workflows/verification.yml', b'verification/pom.xml',
                     b'verification/README.md\nnotes.md', b'verification/\xff.md', b'verification/a.md.java'):
            with self.subTest(path=path):
                self.assertFalse(selection.docs_only(raw + change(path), '4'))

    def test_moved_source_modes_and_incomplete_lists_require_full_matrix(self):
        doc = change(b'verification/sample/README.md', b'000000 100644', b'A')
        moved = change(b'verification/sample/src/Test.java', b'100644 000000', b'D') + doc
        for raw, count in ((moved, '1'), (moved, '2'), (doc, '2'), (doc, ''), (doc[:-1], '1'), (b'', '0'),
                           (change(b'README.md', b'100644 100755'), '1'),
                           (change(b'README.md', b'120000 120000'), '1'),
                           (change(b'README.md', b'160000 160000'), '1')):
            with self.subTest(raw=raw, count=count):
                self.assertFalse(selection.docs_only(raw, count))

    def test_late_code_change_cannot_hide_behind_a_long_document_list(self):
        docs = b''.join(change(f'verification/doc-{i}.md'.encode()) for i in range(300))
        self.assertTrue(selection.docs_only(docs, '300'))
        self.assertFalse(selection.docs_only(docs + change(b'verification/build.gradle'), '301'))

    def test_untrusted_event_and_missing_revision_are_not_diff_options(self):
        for event in ('push', 'workflow_dispatch', 'schedule', 'pull_request', ''):
            with self.subTest(event=event):
                self.assertEqual(selection.scope({'GITHUB_EVENT_NAME': event, 'GITHUB_SHA': '--all',
                                                  'CHANGED_FILES': '1'}), 'full')
