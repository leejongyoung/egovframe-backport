import hashlib
import io
import stat
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo

from tools import web_sample


SAMPLE = web_sample.SAMPLES[1]
PREFIX = f'egovframe-web-sample-{SAMPLE.commit}/'
POM = (b'<project>\r\n<version>5.0.0</version><dependencies><dependency>'
       b'<artifactId>spring-webmvc</artifactId><version>6.2.11</version></dependency></dependencies>'
       b'<skipTests>true</skipTests>\r\n</project>')


def archive(*extra, commit=SAMPLE.commit):
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w') as output:
        output.comment = commit.encode('ascii')
        output.writestr(PREFIX + 'pom.xml', POM)
        for entry in extra:
            output.writestr(entry, b'content')
    return ZipFile(buffer)


class WebSampleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_size_and_digest_checked_before_opening_zip(self):
        data = b'original'
        sample = replace(SAMPLE, sha256=hashlib.sha256(data).hexdigest(), size=len(data))
        for damaged in (data[:-1], data + b'extra', b'Original'):
            stream = io.BytesIO(damaged)
            with self.subTest(data=damaged), self.assertRaisesRegex(ValueError, 'SHA-256'):
                web_sample.verified(stream, sample)
            self.assertLessEqual(stream.tell(), len(data) + 1)

    def test_wrong_commit_and_non_local_paths_or_links_rejected(self):
        with archive(commit=web_sample.SAMPLES[0].commit) as source, self.assertRaises(ValueError):
            web_sample.extract(source, SAMPLE, self.root / 'wrong')
        link = ZipInfo(PREFIX + 'link')
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for index, entry in enumerate(('other/pom.xml', PREFIX + '../outside', PREFIX + '/outside',
                                       PREFIX + '..\\outside', link)):
            with self.subTest(entry=entry), archive(entry) as source, self.assertRaises(ValueError):
                web_sample.extract(source, SAMPLE, self.root / str(index))
        self.assertFalse((self.root / 'outside').exists())

    def test_colliding_member_cannot_overwrite_pom(self):
        dest = self.root / 'src'
        with archive(PREFIX + './pom.xml') as source, self.assertRaises(FileExistsError):
            web_sample.extract(source, SAMPLE, dest)
        self.assertEqual((dest / 'pom.xml').read_bytes(), POM)

    def test_test_only_pom_preserves_original_and_its_versions(self):
        dest = self.root / 'src'
        with archive(PREFIX + 'src/main/webapp/index.jsp') as source:
            web_sample.extract(source, SAMPLE, dest)
        self.assertEqual((dest / 'pom.xml').read_bytes(), POM)
        model = ET.parse(dest / 'pom-tests.xml')
        self.assertEqual(model.findtext('skipTests'), 'false')
        versions = {d.findtext('artifactId'): (d.findtext('version'), d.findtext('scope'))
                    for d in model.findall('dependencies/dependency')}
        self.assertEqual(versions['spring-webmvc'], ('6.2.11', None))
        self.assertEqual(versions['expressly'], ('5.0.0', 'test'))
        self.assertEqual((dest / 'src/main/webapp/index.jsp').read_bytes(), b'content')

    def test_dev_runs_preserve_pom_and_do_not_reuse_maven_or_target(self):
        root = self.root.resolve()
        dev = web_sample.DEV
        path = root / f'{dev.commit}.zip'
        pom = b'<project><version>5.1.0</version><packaging>war</packaging></project>'
        with ZipFile(path, 'w') as output:
            output.comment = dev.commit.encode('ascii')
            output.writestr(f'egovframe-web-sample-{dev.commit}/pom.xml', pom)
        pin = replace(dev, size=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        with patch.object(web_sample, 'DEV_WORK', root), patch.object(web_sample, 'DEV', pin):
            first = web_sample.prepare(fetch=False, dev=True)
            (first / 'maven/stale.jar').touch()
            (first / dev.tag / 'target').mkdir()
            second = web_sample.prepare(fetch=False, dev=True)
            self.assertEqual(list((second / 'maven').iterdir()), [])
            self.assertEqual(ET.parse(second / 'settings.xml').getroot().tag, 'settings')
            self.assertEqual(list((second / dev.tag).iterdir()), [second / dev.tag / 'pom.xml'])
            self.assertEqual((second / dev.tag / 'pom.xml').read_bytes(), pom)
            with path.open('r+b') as stream:
                stream.write(b'XX')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                web_sample.prepare(fetch=False, dev=True)
            self.assertEqual(set(root.glob('run-*')), {first, second})

    def test_dev_duplicate_method_cannot_replace_a_missing_test(self):
        reports = self.root / 'target/surefire-reports'
        reports.mkdir(parents=True)
        for name, methods in web_sample.DEV_TESTS.items():
            suite = ET.Element('testsuite', name=name, tests=str(len(methods)), errors='0', skipped='0', failures='0')
            ET.SubElement(ET.SubElement(suite, 'properties'), 'property', name='java.version', value='17.0.1')
            for method in sorted(methods):
                ET.SubElement(suite, 'testcase', classname=name, name=method)
            ET.ElementTree(suite).write(reports / f'TEST-{name}.xml')
        self.assertEqual(web_sample.check_tests(self.root, web_sample.DEV), 39)
        path = reports / 'TEST-egovframework.example.sample.web.EgovSampleControllerHttpMethodTest.xml'
        tree = ET.parse(path)
        tree.find("./testcase[@name='rootGet']").set('name', 'rootPost')
        tree.write(path)
        with self.assertRaisesRegex(ValueError, 'EgovSampleControllerHttpMethodTest'):
            web_sample.check_tests(self.root, web_sample.DEV)

    def test_missing_or_skipped_cases_cannot_count_as_a_pass(self):
        reports = self.root / 'target/surefire-reports'
        reports.mkdir(parents=True)
        with self.assertRaises(ValueError):
            web_sample.check_tests(self.root, SAMPLE)
        for name in web_sample.TESTS:
            (reports / f'TEST-{name}.xml').write_text(
                f'<testsuite name="{name}" tests="1" errors="0" skipped="0" failures="0">'
                '<properties><property name="java.version" value="17.0.1"/></properties>'
                f'<testcase classname="{name}" name="test"><skipped/></testcase></testsuite>', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '시험 결과'):
            web_sample.check_tests(self.root, SAMPLE)
