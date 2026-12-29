import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from verification.transition.portal import run


class PortalWarTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.module = Path(folder.name)
        self.target = self.module / 'target'
        self.classes = self.target / 'classes'
        self.app = 'org/egovframe/backport/portal/PortalApplication.class'
        (self.classes / self.app).parent.mkdir(parents=True)
        (self.classes / self.app).write_bytes(b'application')
        (self.classes / 'application.properties').write_bytes(b'Globals.Auth=security')
        (self.module / 'pom.xml').write_bytes(b'<project/>')
        self.packages = {name: hashlib.sha256(name.encode()).hexdigest() for name in run.starters.SOURCES}

    def package(self, *, version='4.1.4', replacements=None):
        files = {f'WEB-INF/lib/trial-{name}-1.jar': name.encode() for name in self.packages}
        files.update({f'WEB-INF/lib/spring-boot-{version}.jar': b'boot',
                      'META-INF/maven/org.egovframe.backport/portal/pom.xml': b'<project/>',
                      f'WEB-INF/classes/{self.app}': b'application',
                      'WEB-INF/classes/application.properties': b'Globals.Auth=security'})
        files.update(replacements or {})
        path = self.target / 'portal-1.war'
        with ZipFile(path, 'w') as archive:
            for name, content in files.items():
                if content is not None:
                    archive.writestr(name, content)
        return path

    def test_rejects_same_coordinates_from_other_trial(self):
        path = self.package()
        self.assertEqual(run.check_war(self.module, self.packages, '4.1.4'), hashlib.sha256(path.read_bytes()).hexdigest())
        for value in (None, b'prior starter'):
            self.package(replacements={'WEB-INF/lib/trial-access-1.jar': value})
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, '스타터'):
                run.check_war(self.module, self.packages, '4.1.4')

    def test_different_profile_or_version_is_not_the_tested_portal(self):
        self.package(replacements={'WEB-INF/classes/application.properties': b'Globals.Auth=session'})
        with self.assertRaisesRegex(ValueError, '내용'):
            run.check_war(self.module, self.packages, '4.1.4')
        self.package(version='3.5.16')
        with self.assertRaisesRegex(ValueError, 'Boot'):
            run.check_war(self.module, self.packages, '4.1.4')
