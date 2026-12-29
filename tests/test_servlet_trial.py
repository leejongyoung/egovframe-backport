import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from tools import servlet_trial


JAVAEE = 'WEB-INF/lib/javaee-api-8.0.1.jar'
LEGACY = 'WEB-INF/lib/servlet-api-2.5.jar'
SERVLET = 'javax/servlet/Servlet.class'


def jar(path):
    data = BytesIO()
    with ZipFile(data, 'w') as archive:
        archive.writestr(path, b'class')
    return data.getvalue()


def war(path, entries):
    with ZipFile(path, 'w', compression=ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)


class ServletTrialTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / 'baseline.war'
        self.trial = Path(tmp.name) / 'control.war'
        self.retained = {
            'WEB-INF/lib/': b'',
            'WEB-INF/lib/jstl-api-1.2.jar': jar('javax/servlet/jsp/jstl/core/Config.class'),
            'WEB-INF/web.xml': b'<web-app/>',
            'docs/servlet-api-2.5.jar': b'reference',
        }
        self.original = {JAVAEE: jar(SERVLET), LEGACY: jar(SERVLET), **self.retained}
        war(self.base, self.original)

    def test_only_two_exact_paths_removed_in_separate_war(self):
        before = self.base.read_bytes()
        servlet_trial.create_variant(self.base, self.trial)
        self.assertEqual(before, self.base.read_bytes())
        with ZipFile(self.trial) as result:
            self.assertEqual(list(self.retained), result.namelist())
            self.assertEqual(self.retained, {name: result.read(name) for name in result.namelist()})

    def test_previous_result_or_baseline_cannot_be_overwritten(self):
        self.trial.write_bytes(b'previous run')
        for path in (self.base, self.trial):
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                servlet_trial.create_variant(self.base, path)
            self.assertEqual(before, path.read_bytes())

    def test_wrong_or_missing_provider_leaves_no_output(self):
        for source in ({JAVAEE: jar(SERVLET)}, {JAVAEE: jar('javax/ejb/EJB.class'), LEGACY: jar(SERVLET)}):
            war(self.base, {**source, **self.retained})
            with self.assertRaises(ValueError):
                servlet_trial.create_variant(self.base, self.trial)
            self.assertFalse(self.trial.exists())

    def test_residual_servlet_in_classes_or_unexpected_library_fails(self):
        for path, data in [('WEB-INF/classes/' + SERVLET, b'other'),
                           ('WEB-INF/lib/another.jar', jar(SERVLET)),
                           ('WEB-INF/lib/versions.jar', jar('META-INF/versions/11/' + SERVLET))]:
            with self.subTest(path=path):
                war(self.base, {**self.original, path: data})
                with self.assertRaisesRegex(ValueError, 'javax.servlet.Servlet'):
                    servlet_trial.create_variant(self.base, self.trial)
                self.assertFalse(self.trial.exists())

    def test_deployed_copy_cannot_change_replace_or_drop_other_entries(self):
        for entries in ({**self.retained, 'WEB-INF/web.xml': b'<bad-app/>'},
                        {**self.retained, 'WEB-INF/lib/extra.jar': jar('other.class')},
                        {**self.retained, LEGACY: jar(SERVLET)},
                        {k: v for k, v in self.retained.items() if k != 'WEB-INF/web.xml'}):
            war(self.trial, entries)
            with self.assertRaises(ValueError):
                servlet_trial.check_variant(self.base, self.trial)

    def test_duplicate_zip_entry_cannot_hide_a_changed_file(self):
        war(self.trial, self.retained)
        for path in (self.trial, self.base):
            with ZipFile(path, 'a') as package, self.assertWarns(UserWarning):
                package.writestr('WEB-INF/web.xml', self.retained['WEB-INF/web.xml'])
            with self.assertRaisesRegex(ValueError, '중복'):
                servlet_trial.check_variant(self.base, self.trial)
            war(self.trial, self.retained)
