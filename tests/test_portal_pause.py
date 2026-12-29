from copy import deepcopy
import hashlib
from io import BytesIO
import unittest
from zipfile import ZipFile

from verification.transition.portal.persistent import flow, pause


class PauseTests(unittest.TestCase):
    def setUp(self):
        rows = [flow.item(7, flow.TITLE), *flow.SEED]
        audit = [{'actor': 'editor', 'action': 'APPLY', 'createdAt': '2026-12-29T11:32:01.123456'},
                 {'actor': 'editor', 'action': 'ATTACH', 'createdAt': '2026-12-29T11:32:02'}]
        state = {'rows': rows, 'audit': audit, 'attachment_sha256': hashlib.sha256(flow.CONTENT).hexdigest()}
        self.before = {**state, 'entry': flow.SEED, 'boot': flow.BOOTS['before'], 'id': 7, 'summary': None}
        cells = [['제목', '신청자', '상태'], *[[row['title'], 'editor', row['status']] for row in rows]]
        users = [{'username': 'approver', 'role': 'APPROVER'}, {'username': 'editor', 'role': 'EDITOR'}]
        reads = {user['username']: deepcopy({**state, 'availability': {'paused': True}, 'xlsx': cells,
                 'me': {**user, 'boot': flow.BOOTS['switch']}, 'users': users if user == users[0] else None})
                 for user in users}
        operations = ('apply', 'retry', 'approve', 'attach', 'replace', 'import', 'summary')
        denied = {op: {'status': 503, 'body': {'paused': True}} for op in operations}
        self.result = {'entry': reads, 'denied': denied, 'exit': deepcopy(reads)}
        pause.check(self.result, self.before)

    def test_conflict_permission_error_or_generic_unavailability_cannot_prove_pause(self):
        for status, body in [(409, {'paused': True}), (403, {'paused': True}), (503, {}), (503, {'paused': 1}),
                             (503, {'paused': True, 'debug': 'unexpected'})]:
            self.result['denied']['apply'] = {'status': status, 'body': body}
            with self.subTest(status=status, body=body), self.assertRaises(ValueError):
                pause.check(self.result, self.before)

    def test_missing_bulk_upload_or_summary_is_not_a_complete_freeze(self):
        for key in ('import', 'summary'):
            altered = deepcopy(self.result)
            del altered['denied'][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                pause.check(altered, self.before)

    def test_changes_visible_to_only_one_role_are_rejected(self):
        for phase, role, key, value in [('entry', 'editor', 'users', self.result['entry']['approver']['users']),
                                        ('entry', 'approver', 'availability', {'paused': 1}),
                                        ('exit', 'editor', 'attachment_sha256', hashlib.sha256(b'other').hexdigest()),
                                        ('exit', 'approver', 'audit', self.before['audit'][::-1]),
                                        ('exit', 'editor', 'xlsx', self.result['entry']['editor']['xlsx'][1:]),
                                        ('exit', 'approver', 'rows', [flow.item(7, flow.TITLE, 'APPROVED'), *flow.SEED])]:
            altered = deepcopy(self.result)
            altered[phase][role][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                pause.check(altered, self.before)

    def test_workbook_uses_shared_string_indices_and_rejects_formula_cells(self):
        namespace = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
        for formula in ('', '<f>1+1</f>'):
            data = BytesIO()
            with ZipFile(data, 'w') as book:
                book.writestr('xl/sharedStrings.xml', f'<sst xmlns="{namespace}"><si><t>editor</t></si>'
                              '<si><t>제설</t></si><si><t>PENDING</t></si></sst>')
                book.writestr('xl/worksheets/sheet1.xml', f'<worksheet xmlns="{namespace}"><sheetData><row r="1">'
                              f'<c r="A1" t="s">{formula}<v>1</v></c><c r="B1" t="s"><v>0</v></c>'
                              '<c r="C1" t="s"><v>2</v></c></row></sheetData></worksheet>')
            if formula:
                with self.assertRaises(ValueError):
                    pause._cells(data.getvalue())
            else:
                self.assertEqual(pause._cells(data.getvalue()), [['제설', 'editor', 'PENDING']])
