from hashlib import sha256
import sqlite3
import unittest

from verification.transition.portal.persistent import backup
from verification.transition.portal.persistent.mysql import mariadb


class PortalBackupTests(unittest.TestCase):
    def setUp(self):
        # 로컬 SQL로 행 경계·바이너리·NULL 대조만 시험한다. 실제 백업은 3종 DB 실행에서 확인한다.
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.create_function('sha2', 2, self.sha2)
        self.db.executescript("""
            CREATE TABLE portal_schema(version);
            INSERT INTO portal_schema VALUES (2);
            CREATE TABLE work_request(id INTEGER PRIMARY KEY AUTOINCREMENT, applicant, title, status,
                                      approved_by, request_key);
            INSERT INTO work_request VALUES (1, 'editor', '제목', 'PENDING', NULL, 'k');
            CREATE TABLE work_attachment(request_id, filename, content);
            INSERT INTO work_attachment VALUES (1, '문서.bin', X'0009FF');
            CREATE TABLE work_audit(id INTEGER PRIMARY KEY AUTOINCREMENT, request_id, actor, action, created_at);
            INSERT INTO work_audit VALUES (1, 1, 'editor', 'APPLY', '2026-12-29 00:00:00');
            CREATE TABLE work_summary(report_day, pending_count, approved_count);
        """)

    @staticmethod
    def sha2(value, bits):
        if bits != 256:
            raise ValueError('SHA-256만 사용')
        return sha256(value.encode() if isinstance(value, str) else value).hexdigest()

    def digests(self):
        rows = []
        for statement in backup._business_sql(mariadb).split(';'):
            rows.extend(f'{kind}\t{digest}' for kind, digest in self.db.execute(statement))
        for table in ('work_request', 'work_audit'):
            following, maximum = self.db.execute(
                f'SELECT seq + 1, (SELECT MAX(id) FROM {table}) FROM sqlite_sequence WHERE name = ?', (table,)
            ).fetchone()
            rows.append(f'{table}\t{following}\t{maximum}')
        return backup._digests('\n'.join(rows))

    def test_matching_request_count_does_not_cover_corruption_or_sequence_drift(self):
        initial, requests = self.digests()
        for mutation in ["UPDATE work_attachment SET content = X'0009FE'",
                         "UPDATE work_attachment SET filename = '다른문서.bin'",
                         "UPDATE work_audit SET created_at = '2026-12-29 00:00:01'",
                         "UPDATE work_audit SET actor = 'approver'",
                         "INSERT INTO work_summary VALUES ('2026-12-29', 1, 0)",
                         'UPDATE sqlite_sequence SET seq = seq + 1']:
            with self.subTest(mutation=mutation):
                self.db.execute(mutation)
                changed, same_requests = self.digests()
                self.assertNotEqual(changed, initial)
                self.assertEqual(requests, same_requests)
                self.db.rollback()

    def test_request_fingerprint_distinguishes_boundaries_null_and_approval(self):
        fingerprints = {self.digests().requests}
        for mutation in ["approved_by = ''", "approved_by = 'approver', status = 'APPROVED'",
                         "applicant = 'editor\t', title = '제목'", "applicant = 'editor', title = '\t제목'",
                         "request_key = 'K'"]:
            self.db.execute('UPDATE work_request SET ' + mutation)
            changed = self.digests().requests
            self.assertNotIn(changed, fingerprints)
            fingerprints.add(changed)
            self.db.rollback()

    def test_sequence_change_alone_cannot_prove_rollback_or_hide_original_mutation(self):
        baseline = self.digests()
        self.db.execute("UPDATE work_request SET status = 'APPROVED', approved_by = 'approver'")
        switched = self.digests()
        self.db.execute('UPDATE sqlite_sequence SET seq = seq + 1')
        drifted = self.digests()
        with self.assertRaisesRegex(ValueError, '신청 내역'):
            backup._check_restore(switched, drifted, switched.state)
        with self.assertRaisesRegex(ValueError, '원본 DB'):
            backup._check_restore(switched, baseline, drifted.state)

    def test_missing_business_data_or_reused_sequence_is_not_a_valid_baseline(self):
        for mutation in ['DELETE FROM work_attachment', 'DELETE FROM work_audit',
                         'UPDATE portal_schema SET version = 1', 'UPDATE sqlite_sequence SET seq = 0']:
            with self.subTest(mutation=mutation):
                self.db.execute(mutation)
                with self.assertRaises(ValueError):
                    self.digests()
                self.db.rollback()
