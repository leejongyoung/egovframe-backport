import unittest

from verification.transition.portal.persistent.mysql import _check_mysql_reader


class MySQLReaderTests(unittest.TestCase):
    session = 'portal_reader@%\tportal\tNONE\t1'
    grants = ('GRANT USAGE ON *.* TO `portal_reader`@`%`\n'
              'GRANT SELECT ON `portal`.* TO `portal_reader`@`%`')

    def test_matching_grants_alone_do_not_prove_a_reader_session(self):
        for session in ('portal@%\tportal\tNONE\t1', 'portal_reader@%\trestored\tNONE\t1',
                        'portal_reader@%\tportal\t`writer`@`%`\t1', 'portal_reader@%\tportal\tNONE\t0'):
            with self.subTest(session=session), self.assertRaisesRegex(ValueError, '신청 조회'):
                _check_mysql_reader(session + '\n' + self.grants)

    def test_successful_read_does_not_authorize_extra_grants(self):
        for grants in (self.grants.replace('USAGE', 'CREATE'), self.grants.replace('SELECT', 'SELECT, INSERT'),
                       self.grants + ' WITH GRANT OPTION',
                       self.grants + '\nGRANT SELECT ON `restored`.* TO `portal_reader`@`%`',
                       self.grants + '\nGRANT `writer`@`%` TO `portal_reader`@`%`'):
            with self.subTest(grants=grants), self.assertRaisesRegex(ValueError, 'SELECT'):
                _check_mysql_reader(self.session + '\n' + grants)
