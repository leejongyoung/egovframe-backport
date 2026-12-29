import unittest

from verification.transition.portal.persistent import maria_reader


class MariaReaderTests(unittest.TestCase):
    usage = "GRANT USAGE ON *.* TO `portal_reader`@`%` IDENTIFIED BY PASSWORD '*" + 'A' * 40 + "'"
    select = 'GRANT SELECT ON `portal`.* TO `portal_reader`@`%`'
    proof = f'portal_reader@%\tNULL\t1\n{usage}\n{select}'

    def test_extra_grants_and_delegation_are_not_read_only(self):
        maria_reader._verify(self.proof)
        for result in (self.proof + ' WITH GRANT OPTION',
                       self.proof.replace('SELECT', 'SELECT, INSERT'),
                       self.proof.replace('USAGE', 'SUPER'),
                       self.proof.replace('`portal`', '*'),
                       self.proof + '\n' + self.select.replace('`portal`', '`restored`'),
                       self.proof + '\nGRANT `writer` TO `portal_reader`@`%`'):
            with self.subTest(result=result), self.assertRaises(ValueError) as caught:
                maria_reader._verify(result)
            self.assertNotIn('A' * 40, str(caught.exception))

    def test_matching_grants_do_not_replace_table_access_or_identity(self):
        for login in ('portal@%\tNULL\t1', 'portal_reader@localhost\tNULL\t1',
                      'portal_reader@%\twriter\t1', 'portal_reader@%\tNULL\t0'):
            with self.subTest(login=login), self.assertRaises(ValueError):
                maria_reader._verify(f'{login}\n{self.usage}\n{self.select}')
