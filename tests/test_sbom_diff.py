import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools.sbom import document, hashes, library
from tools.sbom_diff import load, main, report


def jar(version='1', classifier=None, **fields):
    return library('org.example', 'core', version, classifier) | fields


class SbomDiffTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def save(self, items, kind='managed', name='before.json'):
        phase = 'pre-build' if kind == 'managed' else 'build'
        bom = document('4.3.2', kind, phase, {}, items)
        path = self.root / name
        path.write_text(json.dumps(bom), encoding='utf-8')
        return path

    def compare(self, left, right):
        return report(load(self.save(left)), load(self.save(right)))

    def test_versions_and_classifiers_are_not_paired_by_position(self):
        left = [jar('2'), jar('1'), jar('3'), jar('1', 'test+api')]
        right = [jar('4', scope='optional'), jar('2'), jar('1', 'tests')]
        result, changed = self.compare(left, right)
        self.assertTrue(changed)
        self.assertIn('제거 3개 · 공통 1개 · 추가 2개', result)
        self.assertIn('| `org.example:core` | `1`<br>`3` | `2` | `4` |', result)
        self.assertIn('| `org.example:core:test+api` | `1` | — | — |', result)
        self.assertIn('| `org.example:core:tests` | — | — | `1` |', result)
        self.assertIn('| `org.example:core` | 추가 | `4` | — | optional |', result)
        self.assertEqual((result, changed), self.compare(left[::-1], right[::-1]))

    def test_ambiguous_coordinates_and_hashes_are_not_overwritten(self):
        cases = [
            ([jar(), jar(**{'bom-ref': 'distinct'})], '좌표 중복'),
            ([jar(), jar('2', **{'bom-ref': jar()['bom-ref']})], 'bom-ref 중복'),
            ([jar(purl=jar('2')['purl'])], 'PURL'),
            ([jar(purl=jar()['purl'] + '?classifier=a&classifier=b')], 'PURL'),
            ([jar(hashes=hashes('a' * 64) + hashes('b' * 64))], '알고리즘 중복'),
            ([jar(hashes=hashes('a' * 63))], '해시 형식'),
        ]
        for items, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                load(self.save(items))

    def test_rejects_duplicate_json_fields_and_ambiguous_inventory(self):
        path = self.save([])
        original = path.read_text(encoding='utf-8')
        path.write_text('{"components": [],' + original[1:], encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'JSON 키 중복'):
            load(path)
        bom = json.loads(original)
        bom['metadata']['properties'].append({'name': 'egov:inventory', 'value': 'verification-resolved'})
        path.write_text(json.dumps(bom), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '목록 속성 중복'):
            load(path)
        bom['specVersion'] = '1.5'
        path.write_text(json.dumps(bom), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'CycloneDX 1.6'):
            load(path)

    def test_hash_drift_is_distinct_from_missing_jar_evidence(self):
        pom = [{'type': 'build-meta', 'hashes': hashes('f' * 64)}]
        left = [jar(hashes=hashes('a' * 64)), jar('1', 'tests', externalReferences=pom)]
        right = [jar(hashes=hashes('b' * 64)), jar('1', 'tests', hashes=hashes('c' * 64))]
        result, changed = self.compare(left, right)
        self.assertTrue(changed)
        self.assertIn('해시 비교 가능 1개 · 불일치 1개', result)
        self.assertIn('core@1` | SHA-256 해시 불일치 | ' + 'a' * 64 + ' | ' + 'b' * 64, result)
        self.assertIn('core:tests@1` | SHA-256 해시 기재 차이 | 미기재 | ' + 'c' * 64, result)
        self.assertNotIn('f' * 64, result)

    def test_declarations_include_url_expression_and_scope(self):
        original = {'license': {'id': 'MIT', 'url': 'https://example.org/old'}}
        revised = {'license': {'id': 'MIT', 'url': 'https://example.org/new'}}
        left = [jar(licenses=[original]), jar('2', licenses=[{'expression': 'MIT OR ISC'}])]
        right = [jar(licenses=[revised], scope='required'), jar('2')]
        result, changed = self.compare(left, right)
        self.assertTrue(changed)
        self.assertIn('https://example.org/old', result)
        self.assertIn('https://example.org/new', result)
        self.assertIn('MIT OR ISC"}` | — |', result)
        self.assertIn('core@1` | scope | excluded | required |', result)

    def test_order_case_and_reference_ids_do_not_create_drift(self):
        licenses = [{'license': {'id': 'MIT'}}, {'license': {'name': 'Other'}}]
        other = [{'alg': 'SHA-512', 'content': '1' * 128}]
        left = jar(licenses=licenses, hashes=hashes('a' * 64) + other)
        right = jar(licenses=licenses[::-1], hashes=other + hashes('A' * 64), **{'bom-ref': 'new'})
        result, changed = self.compare([left], [right])
        self.assertFalse(changed)
        self.assertIn('해시 비교 가능 1개 · 불일치 0개', result)

    def test_cli_mixed_requires_override_and_strict_writes_before_failing(self):
        before = self.save([jar(hashes=hashes('a' * 64))])
        after = self.save([jar(hashes=hashes('b' * 64))], 'verification-resolved', 'after.json')
        output = self.root / 'reports' / 'diff.md'
        args = [str(before), str(after), '--output', str(output)]
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            main(args)
        self.assertEqual(2, error.exception.code)
        self.assertFalse(output.exists())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(1, main([*args, '--strict', '--allow-mixed']))
            result = output.read_text(encoding='utf-8')
            self.assertIn('목록 종류가 다릅니다', result)
            self.assertIn('해시 불일치', result)
            self.assertNotIn(str(self.root), result)
            self.assertEqual(0, main([*args, '--allow-mixed']))
            self.assertEqual(0, main([str(before), str(before), '--strict', '--output', str(output)]))


if __name__ == '__main__':
    unittest.main()
