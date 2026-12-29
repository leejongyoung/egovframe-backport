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

    def query(self, container, password, database, sql):
        db = self.db if database == 'portal' else self.restored
        for table in ('work_request', 'work_audit'):
            sql = sql.replace(backup._identity_sql(mariadb, table),
                              f"SELECT '{table}', (SELECT seq + 1 FROM sqlite_sequence WHERE name = '{table}'), "
                              f"MAX(id) FROM {table};")
        return '\n'.join('\t'.join(map(str, row)) for statement in sql.split(';') for row in db.execute(statement))

    def digests(self):
        return backup._readback(self, None, None, 'portal')

    def restore(self, container, password, database, data):
        self.assertEqual(database, 'restored')
        self.restored = sqlite3.connect(':memory:')
        self.addCleanup(self.restored.close)
        self.restored.create_function('sha2', 2, self.sha2)
        self.restored.executescript(data.decode())

    def dump(self):
        # SQLite 실제 덤프에 MySQL 계열의 완료 주석 형식만 붙인다.
        return ('\n'.join(self.db.iterdump()) + '\n-- Dump completed on 2026-12-29  0:00:00\n').encode()

    def test_frozen_restore_preserves_consumed_numbers_and_rejects_partial_dump(self):
        self.db.execute("UPDATE sqlite_sequence SET seq = 9 WHERE name = 'work_audit'")
        baseline = self.digests().state
        data = self.dump()
        proof = backup.restore_frozen(self, None, None, data, baseline)
        self.assertEqual(proof, {'dump_bytes': len(data), 'dump_sha256': sha256(data).hexdigest(),
                                 'switched_sha256': baseline, 'restored_sha256': baseline})
        for partial in (b'', data[:-4], data.split(b'-- Dump completed')[0]):
            with self.assertRaisesRegex(ValueError, '백업'):
                backup.restore_frozen(self, None, None, partial, baseline)

    def test_frozen_restore_rejects_sequence_drift_on_either_database(self):
        baseline, data = self.digests().state, self.dump()
        self.db.execute("UPDATE sqlite_sequence SET seq = seq + 1 WHERE name = 'work_request'")
        with self.assertRaisesRegex(ValueError, '원본 DB'):
            backup.restore_frozen(self, None, None, data, baseline)
        with self.assertRaisesRegex(ValueError, '복원 지문'):
            backup.restore_frozen(self, None, None, data, self.digests().state)

    def test_frozen_receipt_rejects_missing_fields_and_legacy_write_loss(self):
        baseline = self.digests().state
        proof = backup.restore_frozen(self, None, None, self.dump(), baseline)
        self.db.execute("UPDATE work_request SET status = 'APPROVED', approved_by = 'approver'")
        for delta in ({'dump_bytes': True}, {'dump_bytes': 0}, {'dump_sha256': 'x' * 64},
                      {'switched_sha256': self.digests().state}, {'restored_sha256': None}):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                backup.check_frozen(proof | delta, baseline)
        del proof['dump_bytes']
        with self.assertRaises(ValueError):
            backup.check_frozen(proof, baseline)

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
