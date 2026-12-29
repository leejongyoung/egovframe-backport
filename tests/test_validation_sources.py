import unittest
from io import BytesIO
from zipfile import ZipFile

from tools import validation_sources as vs


def archive(entries):
    data = BytesIO()
    with ZipFile(data, 'w') as jar:
        for path, content in entries.items():
            jar.writestr(path, content)
    return data.getvalue()


class ValidationSourcesTest(unittest.TestCase):
    def setUp(self):
        field = vs.vi.FIELD + '.java'
        self.tree = {vs.MODULE + 'src/java/' + field: b'class FieldChecks {}\n',
                     vs.MODULE + 'tiger/src/java/' + vs.HANDLER: b'class ValidatorNamespaceHandler {}\n',
                     vs.MODULE + 'src/test/' + field: b'not production'}
        self.sources = {'META-INF/MANIFEST.MF': b'Manifest-Version: 1.0\n',
                        field: b'class FieldChecks {}\r\n', vs.HANDLER: b'class ValidatorNamespaceHandler {}\n'}
        header = b'\xca\xfe\xba\xbe\x00\x00\x00/'
        self.binary = {'META-INF/MANIFEST.MF': b'Manifest-Version: 1.0\n',
                       vs.vi.FIELD + '.class': header, vs.HANDLER[:-5] + '.class': header}

    def compare(self):
        return vs.compare(archive(self.tree), archive(self.sources), archive(self.binary))

    def test_tiger_handler_retains_legacy_target(self):
        result = self.compare()
        self.assertEqual(result['java'], {'crlf-only': 1, 'identical': 1})
        self.assertEqual(result['pavlab_classes'], {'src/java/ major 47': 1, 'tiger/src/java/ major 47': 1})
        self.binary[vs.HANDLER[:-5] + '.class'] = b'\xca\xfe\xba\xbe\x00\x00\x001'
        with self.assertRaisesRegex(ValueError, 'ValidatorNamespaceHandler.class'):
            self.compare()

    def test_tiger_cannot_shadow_ordinary_source(self):
        self.tree[vs.MODULE + 'tiger/src/java/' + vs.vi.FIELD + '.java'] = b'other'
        with self.assertRaisesRegex(ValueError, '경로 중복'):
            self.compare()

    def test_non_line_ending_change_is_not_ignored(self):
        self.sources[vs.vi.FIELD + '.java'] = b'class FieldChecks {} \r\n'
        with self.assertRaisesRegex(ValueError, 'FieldChecks.java'):
            self.compare()
