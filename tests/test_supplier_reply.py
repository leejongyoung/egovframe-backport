import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools import supplier_reply as reply


class SupplierReplyTest(unittest.TestCase):
    def setUp(self):
        self.pins = reply.scope()
        self.files = {}
        for url, pin in self.pins.items():
            event = dict(action='initial', published_at='2026-01-01T10:00:00+09:00',
                         bytes=pin.size, sha256=pin.sha256, build='example')
            if pin.gav[2] == '5.1.0':
                self.files[url] = {'Beta': 'unpublished', 'Beta-2': [event]}
                self.mvc = url
            else:
                self.files[url] = {'4.3.2': [event]}
        self.build = dict(origin='https://example.org/builds/1', repository='https://example.org/runtime',
                          commit='1234567890' * 4, cwd='.', commands=['mvn clean package'])
        self.doc = dict(issuer='시험 전용', origin='https://example.org/replies/1',
                        replied_at='2026-01-02T00:00:00Z', builds={'example': self.build}, files=self.files)

    def check(self):
        reply.validate(json.dumps(self.doc), self.pins)

    def reject(self, obj, key, values):
        original = obj.pop(key)
        with self.subTest(missing=key), self.assertRaises(ValueError):
            self.check()
        for value in values:
            obj[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.check()
        obj[key] = original

    def test_exact_module_files_against_retained_ledger(self):
        self.assertEqual({pin.relative.name for pin in self.pins.values()}, {
            name + suffix for name in ('spring-modules-validation-0.9', 'org.egovframe.rte.ptl.mvc-4.3.2',
                                       'egovframe-rte-ptl-mvc-5.1.0') for suffix in ('.pom', '-sources.jar', '.jar')})
        history = self.files.pop(self.mvc)
        with self.assertRaises(ValueError):
            self.check()
        self.files[self.mvc + '?copy'] = history
        with self.assertRaises(ValueError):
            self.check()
        self.files[self.mvc] = history
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_or_inconsistent_evidence(self):
        self.reject(self.doc, 'issuer', [' ', '미확인'])
        self.reject(self.doc, 'origin', ['https://example.org/', 'http://example.org/notice'])
        self.reject(self.build, 'origin', ['https://user@example.org/build', 'https://example.org/build?key=a'])
        self.reject(self.build, 'repository', ['file:///local'])
        self.reject(self.build, 'commands', [[], [' '], 'mvn package', [None]])
        self.reject(self.build, 'commit', ['v5.1.0-Beta-2', 'abcdef0', '0' * 40, 'g' * 40])
        self.reject(self.doc, 'replied_at', ['2026-01-01T00:00:00Z', '2026-01-02'])
        event = self.files[self.mvc]['Beta-2'][0]
        self.reject(event, 'published_at', ['2026-01-01T01:00:00', '2026-02-30T00:00:00Z',
                                            '2026-01-01T00:00:00+09:60', '2026-01-01T00:00:00-00:00'])
        self.reject(event, 'build', ['unlinked'])
        self.reject(event, 'action', ['repost'])
        self.reject(event, 'bytes', [True, float(event['bytes']), event['bytes'] + 1])
        self.reject(event, 'sha256', ['a' * 64])

    def test_beta_history_is_per_file_and_ordered_by_instant(self):
        history = self.files[self.mvc]
        self.reject(history, 'Beta', [[], None, 'unknown'])
        self.reject(history, 'Beta-2', ['retained', 'unpublished'])
        event = history['Beta-2'][0]
        history['Beta'] = [event.copy()]
        history['Beta-2'] = 'retained'
        self.check()
        history['Beta'][0]['sha256'] = 'a' * 64
        history['Beta-2'] = [dict(event, action='repost', published_at='2026-01-01T01:00:01Z',
                                  previous_sha256='a' * 64, reason='포장 설정 변경')]
        self.check()
        repost = history['Beta-2'][0]
        self.reject(repost, 'published_at', ['2026-01-01T01:00:00Z', '2026-01-01T00:59:59Z'])
        self.reject(repost, 'previous_sha256', ['b' * 64])
        self.reject(repost, 'reason', [''])
        self.reject(repost, 'action', ['initial'])

    def test_cli_never_executes_commands_and_keeps_hold(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as output:
            path = Path(directory) / 'reply.json'
            args = ['--input', str(path)]
            self.assertEqual(reply.main([]), 1)
            self.assertEqual(reply.main(args), 1)
            marker = path.with_suffix('.executed')
            self.build['commands'] = [f'touch "{marker}"']
            raw = json.dumps(self.doc)
            path.write_text(raw, encoding='utf-8')
            self.assertEqual(reply.main(args), 0)
            self.assertFalse(marker.exists())
            self.assertIn('9/9', output.getvalue())
            for invalid in ('', '{"files": {},' + raw[1:], '[]'):
                path.write_text(invalid, encoding='utf-8')
                self.assertEqual(reply.main(args), 1)
            self.assertEqual(output.getvalue().count('HOLD'), 6)
