from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from verification.runtime.controls import windows_data as data


PLAIN = 'testParameterMapInsert'
NULLS = 'testParameterMapInsertWithNullValue'


def inserted(method):
    return f'EGOV_INSERT {method} start\nEGOV_INSERT {method} returned'


def success(method):
    return method, 'passed', inserted(method) + '\nEGOV_READBACK ' + method


def suite(*rows):
    root = ET.Element('testsuite', name=data.SUITE, tests=str(len(rows)))
    props = ET.SubElement(root, 'properties')
    for name, value in [('test', data.SUITE), ('java.version', '1.8.0_504'), ('os.name', 'Windows Server 2025'),
                        ('os.arch', 'amd64'), ('file.encoding', 'UTF-8'), ('user.timezone', 'Asia/Seoul'),
                        ('user.country', 'US'), ('user.language', 'en')]:
        ET.SubElement(props, 'property', name=name, value=value)
    for name, status, marker in rows:
        case = ET.SubElement(root, 'testcase', name=name, classname=data.SUITE)
        if status != 'passed':
            ET.SubElement(case, status, message='private message').text = 'private exception'
        ET.SubElement(case, 'system-err').text = 'private diagnostics\n' + marker + '\n'
        ET.SubElement(case, 'system-out').text = 'private bindings'
    for key, outcome in [('errors', 'error'), ('failures', 'failure'), ('skipped', 'skipped')]:
        root.set(key, str(sum(status == outcome for _, status, _ in rows)))
    return ET.tostring(root)


class WindowsDataTest(unittest.TestCase):
    def invoke(self, xml, exit_code):
        out, err = StringIO(), StringIO()
        with TemporaryDirectory() as tmp, redirect_stdout(out), redirect_stderr(err):
            report = Path(tmp) / 'private.xml'
            report.write_bytes(xml)
            status = data.main(['--sql-xml', str(report), '--exit-code', str(exit_code)])
        self.assertNotIn('private', out.getvalue() + err.getvalue())
        self.assertNotIn(tmp, out.getvalue() + err.getvalue())
        return status, json.loads(out.getvalue()) if out.getvalue() else None

    def test_error_codes_stay_with_their_method_and_fail_the_command(self):
        xml = suite((NULLS, 'error', f'EGOV_SQL {NULLS} - 0'), (PLAIN, 'error', f'EGOV_SQL {PLAIN} 42S02 -101'))
        status, result = self.invoke(xml, 1)
        self.assertEqual(1, status)
        self.assertEqual({'sqlstate': '42S02', 'vendor': -101}, result['cases'][PLAIN]['insert'])
        self.assertEqual({'sqlstate': None, 'vendor': 0}, result['cases'][NULLS]['insert'])

    def test_unknown_cause_is_not_an_absent_instrumented_insert(self):
        xml = suite((PLAIN, 'error', f'EGOV_SQL {PLAIN} - -'), (NULLS, 'failure', ''))
        status, result = self.invoke(xml, 1)
        self.assertEqual(1, status)
        self.assertEqual({'sqlstate': None, 'vendor': None}, result['cases'][PLAIN]['insert'])
        self.assertIsNone(result['cases'][NULLS]['insert'])

    def test_replay_requires_both_readbacks_not_just_successful_xml_counts(self):
        plain = success(PLAIN)
        for marker in ['', plain[-1], inserted(NULLS), 'EGOV_READBACK ' + NULLS,
                       inserted(NULLS) + '\nEGOV_READBACK ' + PLAIN,
                       success(NULLS)[2] + '\nEGOV_READBACK ' + NULLS,
                       '\n'.join(reversed(success(NULLS)[2].splitlines()))]:
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                data.sql_report(suite(plain, (NULLS, 'passed', marker)), 0, replay=True)
        xml = suite(plain, (NULLS, 'passed', ''))
        self.assertIsNone(data.sql_report(xml, 0)['cases'][NULLS]['readback'])

    def test_replay_separates_nullable_assertion_failure_from_insert_error(self):
        xml = suite(success(PLAIN), (NULLS, 'failure', inserted(NULLS)))
        result = data.sql_report(xml, 1, replay=True)
        self.assertEqual('8/8', result['cases'][PLAIN]['readback'])
        self.assertEqual(dict(status='failure', readback=None, insert=None, insert_status='returned'),
                         result['cases'][NULLS])
        self.assertEqual(1, data.report_status(result))

    def test_repeat_matches_ids_not_order_and_detects_error_moving_to_readback(self):
        start = f'EGOV_INSERT {NULLS} start'
        baseline = data.sql_report(suite(success(PLAIN), (NULLS, 'error', start)), 1, replay=True)
        diagnostic = data.sql_report(suite((NULLS, 'error', start + f'\nEGOV_SQL {NULLS} 42S02 -101'),
                                           success(PLAIN)), 1, replay=True)
        later = data.sql_report(suite(success(PLAIN), (NULLS, 'error', inserted(NULLS))), 1, replay=True)
        first = data.comparison(dict(baseline=baseline, diagnostic=diagnostic), 'Windows', False)
        second = data.comparison(dict(baseline=baseline, diagnostic=later), 'Windows', False)
        name = f'{data.SUITE}#{NULLS}'
        self.assertTrue(first['matching_outcomes'][name])
        self.assertFalse(second['matching_outcomes'][name])
        self.assertEqual(['error', 'returned'],
                         [case['insert_status'] for case in second['divergence'][name]])
        self.assertEqual([diagnostic['cases'][NULLS], later['cases'][NULLS]],
                         data.repeated(first, second)['divergence']['diagnostic'][name])
        self.assertEqual({f'{data.SUITE}#{PLAIN}': True, name: False},
                         data.repeated(first, second)['stable']['diagnostic'])

    def test_full_pair_keeps_passed_ids_and_separates_missing_skips_and_reactor(self):
        def run(kind):
            return dict(kind=kind, platform=['Linux', 'aarch64', '1.8.0_504'],
                        projects={name: dict(reactor='SUCCESS', cases={}, skip_reasons={}) for name in data.PROJECTS})

        original, control = run('original'), run('services')
        plain, nulls = [f'{data.DATA}:{data.SUITE}#{name}' for name in (PLAIN, NULLS)]
        original['projects'][data.DATA]['cases'] = {plain: 'passed', nulls: 'skipped'}
        original['projects'][data.DATA]['skip_reasons'][nulls] = 'unverified'
        control['projects'][data.DATA]['cases'] = {nulls: 'passed'}
        jpa = data.PROJECTS[1]
        original['projects'][jpa]['reactor'] = 'SKIPPED'
        result = data.paired(original, control)
        self.assertEqual({plain: ['passed', None], nulls: ['skipped', 'passed']},
                         result['divergence'][data.DATA]['cases'])
        self.assertEqual({nulls: ['unverified', None]}, result['divergence'][data.DATA]['skip_reasons'])
        self.assertEqual(['SKIPPED', 'SUCCESS'], result['divergence'][jpa]['reactor'])
        self.assertEqual({}, result['divergence'][jpa]['cases'])
        control['platform'][0] = 'Windows Server 2025'
        with self.assertRaises(ValueError):
            data.paired(original, control)

    def test_skipped_sql_keeps_reason_without_disclosing_message_or_claiming_return(self):
        xml = suite(success(PLAIN), (NULLS, 'skipped', ''))
        baseline = data.sql_report(xml, 0, replay=True)
        diagnostic = data.sql_report(xml.replace(b'private message', b'got: &lt;false&gt;, expected: is &lt;true&gt;'),
                                     0, replay=True)
        result = data.comparison(dict(baseline=baseline, diagnostic=diagnostic), 'Windows', False)
        left, right = result['divergence'][f'{data.SUITE}#{NULLS}']
        self.assertEqual(('unverified', 'assumption'), (left['skip_reason'], right['skip_reason']))
        self.assertIsNone(left['insert_status'])
        self.assertIsNone(right['readback'])
        self.assertNotIn('private', json.dumps(result))

    def test_same_instrumented_source_cannot_stand_for_both_arms(self):
        xml = suite(success(PLAIN), success(NULLS))
        runs = {label: dict(data.sql_report(xml, 0, replay=True), source_sha256='1' * 64)
                for label in ('baseline', 'diagnostic')}
        with self.assertRaises(ValueError):
            data.comparison(runs, 'Windows', False)

    def test_replay_cannot_attach_insert_exception_to_setup_or_returned_call(self):
        error = f'EGOV_SQL {NULLS} 23505 -104'
        for marker in [error, inserted(NULLS) + '\n' + error, f'EGOV_INSERT {PLAIN} start\n' + error]:
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                data.sql_report(suite(success(PLAIN), (NULLS, 'error', marker)), 1, replay=True)

    def test_repeat_rejects_new_jdk_even_when_each_pair_agrees(self):
        xml = suite(success(PLAIN), success(NULLS))
        pairs = []
        for raw in [xml, xml.replace(b'_504', b'_502')]:
            runs = {label: data.sql_report(raw, 0, replay=True) for label in ('baseline', 'diagnostic')}
            pairs.append(data.comparison(runs, 'Windows', False))
        with self.assertRaises(ValueError):
            data.repeated(*pairs)

    def test_cannot_pair_different_jdks_or_label_linux_as_native_windows(self):
        xml = suite(success(PLAIN), success(NULLS))
        baseline = data.sql_report(xml, 0, replay=True)
        for changed in (xml.replace(b'_504', b'_502'),
                        xml.replace(b'Windows Server 2025', b'Linux').replace(b'amd64', b'aarch64')):
            diagnostic = data.sql_report(changed, 0, replay=True)
            with self.assertRaises(ValueError):
                data.comparison(dict(baseline=baseline, diagnostic=diagnostic), 'Windows', False)

    def test_skipped_method_is_not_success_even_if_maven_succeeded(self):
        xml = suite((PLAIN, 'passed', ''), (NULLS, 'skipped', ''))
        self.assertEqual(1, self.invoke(xml, 0)[0])

    def test_rejects_wrong_method_duplicate_and_unsanitized_or_unbounded_marker(self):
        good = f'EGOV_SQL {PLAIN} 23000 -1'
        for marker in [good.replace(PLAIN, NULLS), good + '\n' + good, good + ' private',
                       good.replace('23000', '42/00'), good.replace('-1', '2147483648'), f'EGOV_SQL {PLAIN} 23000 -']:
            with self.subTest(marker=marker):
                xml = suite((PLAIN, 'error', marker), (NULLS, 'passed', ''))
                self.assertEqual((2, None), self.invoke(xml, 1))

    def test_rejects_missing_or_repeated_cases_and_mixed_evidence(self):
        passed = (PLAIN, 'passed', '')
        for xml, code in [(suite(passed), 0), (suite(passed, passed), 0),
                          (suite(passed, (NULLS, 'passed', f'EGOV_SQL {NULLS} 23000 1')), 0),
                          (suite(passed, (NULLS, 'error', '')), 0), (suite(passed, (NULLS, 'passed', '')), 1)]:
            with self.subTest(xml=xml):
                self.assertEqual((2, None), self.invoke(xml, code))
