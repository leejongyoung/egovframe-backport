import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tests.test_native_compare import fixture
from tools import native_compare as native, provenance, receipt_archive as archive


class ReceiptFixture(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.capture = self.root / 'capture'
        self.capture.mkdir()
        self.output = self.root / 'receipt.json'
        self.enterContext(patch.object(archive, 'LEDGER', self.root / 'runs.csv'))
        self.run, self.attempt = '123', '2'
        self.rows = []
        pins = native.sources()
        for system, os_name in native.SYSTEMS.items():
            for line, pin in pins.items():
                name = f'control-{system}-{line}-{self.attempt}'
                revision = dict(pin, LINE=line, RUNNER_OS=os_name, RUNNER_ARCH='X64',
                                GITHUB_REPOSITORY=native.REPOSITORY, GITHUB_SHA='a' * 40,
                                GITHUB_RUN_ID=self.run, GITHUB_RUN_ATTEMPT=self.attempt)
                report, cases = fixture('control', system, line)
                path = self.capture / f'{name}.zip'
                with ZipFile(path, 'w') as z:
                    z.writestr('revision.json', json.dumps(revision))
                    z.writestr('work/result.json', json.dumps(report))
                    z.writestr('work/cases.json', json.dumps(cases))
                self.rows.append(dict(run=self.run, attempt=self.attempt, commit=revision['GITHUB_SHA'],
                                      artifact=name, id=len(self.rows) + 1, zip_sha256=sha256(path.read_bytes()).hexdigest(),
                                      maven_exit=report['exit_code'], **report['totals']))
        self.ledger()

    def ledger(self):
        with archive.LEDGER.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, archive.HEADER)
            writer.writeheader()
            writer.writerows(self.rows)

    def save(self):
        return archive.archive(self.capture, self.output, self.run, self.attempt)


class ReceiptArchiveTests(ReceiptFixture):
    def test_expired_capture_retains_failure_and_skip_without_individual_cases(self):
        (self.capture / 'summary.md').write_text('privateLog')
        pin = self.save()
        raw = self.output.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), pin)
        for private in (b'privateLog', b'conditional', b'org.egovframe.rte', str(self.root).encode()):
            self.assertNotIn(private, raw)
        record = json.loads(raw)
        self.assertEqual(record['decision'], 'HOLD')
        self.assertIs(record['signed'], False)
        failure = record['jobs']['control-linux-line43-2']
        self.assertEqual(failure['maven_exit'], 1)
        self.assertEqual(failure['reactor']['FAILURE'], 1)
        success = record['jobs']['control-linux-line51-2']
        self.assertEqual(success['maven_exit'], 0)
        self.assertEqual(success['totals']['skipped'], 1)
        with self.assertRaises(FileExistsError):
            self.save()
        self.capture.rename(self.root / 'expired')
        moved = self.output.rename(self.root / 'moved.json')
        archive.verify(moved, pin, self.run, self.attempt)
        with self.assertRaises(ValueError):
            archive.verify(moved, pin, self.run, '1')

    def test_separate_pin_and_ledger_reject_substitution_and_extra_fields(self):
        pin = self.save()
        raw = self.output.read_bytes()
        for change in (lambda r: r.update(signed=True), lambda r: r.update(note='privateLog'),
                       lambda r: r['jobs']['control-windows-line43-2']['totals'].update(failures=42),
                       lambda r: r['jobs']['control-linux-line51-2']['reactor'].update(FAILURE=False)):
            record = json.loads(raw)
            change(record)
            changed = provenance.encode(record)
            self.output.write_bytes(changed)
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, '외부'):
                    archive.verify(self.output, pin, self.run, self.attempt)
                with self.assertRaises(ValueError):
                    archive.verify(self.output, sha256(changed).hexdigest(), self.run, self.attempt)

    def test_renamed_or_modified_zip_cannot_supply_another_job(self):
        first, second = (self.capture / f"{row['artifact']}.zip" for row in self.rows[:2])
        first.write_bytes(second.read_bytes())
        with self.assertRaisesRegex(ValueError, 'ZIP SHA-256'):
            self.save()
        self.rows[0]['zip_sha256'] = self.rows[1]['zip_sha256']
        self.ledger()
        with self.assertRaisesRegex(ValueError, '러너'):
            self.save()
        self.assertFalse(self.output.exists())

    def test_case_evidence_with_ambiguous_keys_cannot_be_reused(self):
        row = self.rows[0]
        path = self.capture / f"{row['artifact']}.zip"
        with ZipFile(path) as archive:
            revision = archive.read('revision.json')
            result = archive.read('work/result.json')
        with ZipFile(path, 'w') as archive:
            archive.writestr('revision.json', revision)
            archive.writestr('work/result.json', result)
            archive.writestr('work/cases.json', '{"issues":[],"issues":[{}]}')
        row['zip_sha256'] = sha256(path.read_bytes()).hexdigest()
        self.ledger()
        with self.assertRaisesRegex(ValueError, '중복 JSON 키'):
            self.save()
        self.assertFalse(self.output.exists())

    def test_extra_zip_members_are_not_extracted_even_with_matching_digest(self):
        row = self.rows[0]
        path = self.capture / f"{row['artifact']}.zip"
        with ZipFile(path, 'a') as z:
            z.writestr('../private.log', 'privateLog')
        row['zip_sha256'] = sha256(path.read_bytes()).hexdigest()
        self.ledger()
        with self.assertRaisesRegex(ValueError, 'ZIP 항목'):
            self.save()
        self.assertFalse(self.output.exists())
        self.assertFalse((self.root / 'private.log').exists())

    def test_missing_duplicate_or_inconsistent_ledger_never_creates_partial_receipt(self):
        *incomplete, last = self.rows
        for extra in ([], [incomplete[0]], [dict(last, passed=last['passed'] + 1, tests=last['tests'] + 1)]):
            with self.subTest(extra=extra):
                self.rows = incomplete + extra
                self.ledger()
                with self.assertRaises(ValueError):
                    self.save()
                self.assertFalse(self.output.exists())
