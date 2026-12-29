import hashlib
import unittest
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools import notice_audit as audit


def class_bytes(name, source, *, attribute_count=1):
    def utf8(value):
        raw = value.encode()
        return pack('>BH', 1, len(raw)) + raw

    # #1~4 클래스·상위 클래스, #5~6 Long, #7~9 문자열. #9는 속성이 아닌 단서.
    pool = (utf8(name) + pack('>BH', 7, 1) + utf8('java/lang/Object') + pack('>BH', 7, 3)
            + pack('>BQ', 5, 1) + utf8('SourceFile') + utf8(source) + utf8('Decoy.java'))
    return (pack('>IHHH', 0xcafebabe, 0, 61, 10) + pool
            + pack('>7H', 0x21, 2, 4, 0, 0, 0, attribute_count)
            + pack('>HIH', 7, 2, 8) * attribute_count)


class NoticeAuditTest(unittest.TestCase):
    def archive(self, raw, name='NOTICE', expected=None, version='1.2.3-egov.1'):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'module.jar'
            with ZipFile(path, 'w') as jar:
                jar.writestr(name, raw)
            pin = expected or hashlib.sha256(raw).hexdigest()
            return audit.entries(path, [('notice', name, pin)], version)

    def scan(self, files, version='1.2.3'):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'module.jar'
            with ZipFile(path, 'w') as jar:
                for name, raw in files.items():
                    jar.writestr(name, raw)
            return audit.public_archive(path, hashlib.sha256(path.read_bytes()).hexdigest(), version)

    def links(self, classes, source_names):
        with TemporaryDirectory() as directory:
            binary = Path(directory) / 'module.jar'
            sources = Path(directory) / 'module-sources.jar'
            with ZipFile(binary, 'w') as jar:
                for name, raw in classes.items():
                    jar.writestr(name, raw)
            with ZipFile(sources, 'w') as jar:
                for name in source_names:
                    jar.writestr(name, b'package pkg;')
            with ZipFile(binary) as jar, ZipFile(sources) as src:
                return audit.correspondence(jar, src)

    def test_inner_classes_share_one_source_but_another_package_cannot_substitute(self):
        links = self.links({name + '.class': class_bytes(name, 'Shared.kt')
                            for name in ('pkg/FacadeKt', 'pkg/FacadeKt$1', 'other/FacadeKt', 'other/FacadeKt$1')},
                           ('pkg/Shared.kt', 'other/FacadeKt.java', 'pkg/package-info.java'))
        self.assertEqual((links['linked_classes'], links['referenced_sources']), (2, 1))
        self.assertEqual(links['unlocated'], {'other/FacadeKt.class': 'other/Shared.kt',
                                              'other/FacadeKt$1.class': 'other/Shared.kt'})
        self.assertEqual(links['unlocated_source_paths'], 1)
        self.assertEqual(links['unreferenced'], ['other/FacadeKt.java', 'pkg/package-info.java'])

    def test_versioned_and_undeclared_source_are_not_root_matches(self):
        versioned = 'META-INF/versions/21/pkg/Widget.class'
        links = self.links({versioned: class_bytes('pkg/Widget', 'Widget.java'),
                            'pkg/Helper.class': class_bytes('pkg/Helper', 'Helper.java', attribute_count=0)},
                           ('pkg/Widget.java', 'pkg/Helper.java'))
        self.assertEqual(links['versioned_root_only'], {versioned: 'pkg/Widget.java'})
        self.assertEqual(links['no_source_file'], ['pkg/Helper.class'])
        self.assertEqual(links['unreferenced'], ['pkg/Helper.java', 'pkg/Widget.java'])
        self.assertEqual(links['linked_classes'], 0)

    def test_invalid_class_is_not_counted_as_unavailable_source(self):
        for raw in (class_bytes('X', 'X.java', attribute_count=2), class_bytes('X', '../X.java'),
                    class_bytes('X', 'X.java')[:-1]):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, 'X.class'):
                self.links({'X.class': raw}, ('X.java',))

    def test_requests_distinguish_copies_titles_and_public_attribution(self):
        binary = self.scan({'NOTICE': 'Library 1.2.3\nCopyright 2026 X\n', 'LICENSE': 'Apache License 2.0'})
        sources = self.scan({'JSCH_LICENSE.txt': 'Copyright 2020 X\n'})
        public = self.scan({'NOTICE': 'Library 1.2.3\nCopyright 2023 X\n'})
        links = self.links({'pkg/X.class': class_bytes('pkg/X', 'X.java')}, ('pkg/X.java', 'pkg/package-info.java'))
        pair = {'binary': binary, 'sources': sources, 'correspondence': links,
                'evidence_gaps': 'sources-license:check-apache-text',
                'integration': {'binary': audit.compare_public(public, binary),
                                'sources': audit.compare_public(sources, sources)}}
        self.assertEqual(set(audit.follow_up(pair)), {'sources:locate-main-license', 'sources:locate-notice',
                                                     'binary:reconcile-public-notice', 'sources:verify-package-info'})
        same = self.scan({'NOTICE': 'Library 2.7 M2\n', 'LICENSE': 'Apache License 2.0'})
        pair = {'binary': same, 'sources': same, 'correspondence': links, 'evidence_gaps': ''}
        self.assertEqual(set(audit.follow_up(pair)), {'binary:verify-title', 'sources:verify-title',
                                                     'sources:verify-package-info'})

    def test_only_bom_and_line_endings_are_ignored(self):
        left = self.archive(b'\xef\xbb\xbfTitle\r\nCopyright (c) 2020 X\r\n')
        right = self.archive(b'Title\nCopyright (c) 2020 X\n', 'META-INF/NOTICE.txt')
        self.assertNotEqual(left['notice'][0]['raw_sha256'], right['notice'][0]['raw_sha256'])
        for kind in ('notice', 'copyright'):
            self.assertEqual(audit.compare(left[kind], right[kind]), 'equal')
            for line in ('Copyright (c) 2021 X', 'Copyright (c) 2020 x', 'Copyright (c) 2020  X'):
                changed = self.archive(f'Title\n{line}\n'.encode())
                self.assertEqual(audit.compare(left[kind], changed[kind]), 'conflict')

    def test_repeated_attribution_is_not_collapsed(self):
        line = '© 2020 X\n'.encode()
        one = self.archive(line)['copyright']
        two = self.archive(line * 2)['copyright']
        self.assertEqual(audit.compare(two, one), 'binary-extra')
        self.assertEqual(audit.compare(one, two), 'sources-extra')
        self.assertEqual(audit.compare([], one), 'sources-only')
        self.assertEqual(audit.compare([], []), 'absent')

    def test_mismatched_body_is_not_classified_as_absent(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.archive(b'changed', expected='0' * 64)

    def test_equal_titles_can_conflict_with_expected_version(self):
        notice = self.archive(b'Spring Data JPA 2.7 M2 (2021.2.0)\n', version='3.5.13-egov.2')['notice'][0]
        self.assertEqual((notice['title_version'], notice['version_check']), ('2.7 M2', 'conflict'))
        base = self.archive(b'Library 1.2.3 (2020.1.2)\n')['notice'][0]
        self.assertEqual(base['version_check'], 'base')
        no_version = self.archive(b'Library\nComponent 1.2.3-egov.1\n')['notice'][0]
        self.assertEqual(no_version['version_check'], 'unparsed')

    def test_only_the_expected_title_suffix_can_be_set_aside(self):
        public = self.scan({'NOTICE': 'Library 1.2.3\nCopyright 2023 X\n'})
        center = self.archive(b'Library 1.2.3-egov.1\nCopyright 2023 X\n')
        self.assertEqual(audit.compare_public(public, center)['notice'], 'title-version-only')
        for changed in (b'Library 1.2.3-egov.2\nCopyright 2023 X\n',
                        b'Other 1.2.3-egov.1\nCopyright 2023 X\n',
                        b'Library 1.2.3-egov.1\nCopyright 2023 X\n1.2.3-egov.1\n'):
            with self.subTest(changed=changed):
                self.assertEqual(audit.compare_public(public, self.archive(changed))['notice'], 'conflict')
        changed = self.archive(b'Library 1.2.3-egov.1\nCopyright 2026 X\n')
        result = audit.compare_public(public, changed)
        self.assertEqual((result['notice'], result['notice_copyright']), ('conflict', 'conflict'))

    def test_license_lines_cannot_cover_missing_notice_attribution(self):
        public = self.scan({'NOTICE': 'Copyright 2020 X\n'})
        center = self.scan({'JSCH_LICENSE.txt': 'Copyright 2020 X\n'})
        result = audit.compare_public(public, center)
        self.assertEqual(result['copyright'], 'equal')
        self.assertEqual((result['notice'], result['notice_copyright']), ('missing', 'missing'))
        self.assertEqual(result['license'], 'additional')

    def test_missing_repetition_is_not_a_replacement(self):
        public = self.scan({'NOTICE': 'Copyright 2020 X\n' * 2})
        one = self.scan({'NOTICE': 'Copyright 2020 X\n'})
        changed = self.scan({'NOTICE': 'Copyright 2020 X\nCopyright 2021 Y\n'})
        self.assertEqual(audit.compare_public(public, one)['notice_copyright'], 'missing')
        self.assertEqual(audit.compare_public(one, public)['notice_copyright'], 'additional')
        self.assertEqual(audit.compare_public(public, changed)['notice_copyright'], 'conflict')

    def test_unreadable_public_notice_is_not_absent(self):
        with self.assertRaisesRegex(ValueError, '조사 불가'):
            self.scan({'META-INF/NOTICE.txt': b'\xff'})
