import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools import packager_evidence


class PackagerEvidenceTest(unittest.TestCase):
    gav = 'org.example:module:5.1.0'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.builds = {arm: {'jar_plugin': '3.4.1'} for arm in ('a', 'b')}

    def jar(self, arm, *, plugin='3.4.1', level=9, host=3):
        path = self.root / f'{arm}.jar'
        with ZipFile(path, 'w') as archive:
            archive.writestr(ZipInfo('META-INF/MANIFEST.MF'),
                             f'Manifest-Version: 1.0\r\nCreated-By: Maven JAR Plugin {plugin}\r\n\r\n')
            entry = ZipInfo('data.txt')
            entry.create_system = host
            archive.writestr(entry, b'abc' * 4096, compress_type=ZIP_DEFLATED, compresslevel=level)
        return path

    def test_matching_manifest_and_header_traits_do_not_identify_compression(self):
        paths = {'center': self.jar('center'), 'a': self.jar('a', level=0), 'b': self.jar('b', host=0)}
        totals = packager_evidence.evidence({self.gav: paths}, self.builds)['summary']
        first, second = totals['center_a'], totals['center_b']
        self.assertEqual((first['manifest_equal'], first['traits_equal'], first['jar_equal']), (1, 2, 0))
        self.assertEqual((first['same_input_files'], first['same_stream_files']), (2, 1))
        self.assertEqual((second['traits_equal'], second['same_stream_files'], second['jar_equal']), (1, 2, 0))

    def test_changed_manifest_not_counted_as_recompression_or_missing_as_match(self):
        paths = {'center': self.jar('center', plugin='3.5.0'), 'a': None, 'b': self.jar('b')}
        result = packager_evidence.evidence({self.gav: paths}, self.builds)
        pairs = result['modules'][self.gav]['pairs']
        self.assertIsNone(pairs['center_a'])
        self.assertIsNone(pairs['a_b'])
        self.assertFalse(pairs['center_b']['manifest_equal'])
        self.assertEqual((pairs['center_b']['same_input_files'], pairs['center_b']['same_stream_files']), (1, 1))

    def test_matching_jars_cannot_substitute_for_logged_plugin(self):
        paths = {arm: self.jar(arm) for arm in ('center', 'a', 'b')}
        self.builds['b']['jar_plugin'] = '3.5.0'
        with self.assertRaisesRegex(ValueError, '버전 불일치'):
            packager_evidence.evidence({self.gav: paths}, self.builds)

    def test_second_packaging_goal_with_different_version_rejected(self):
        log = ('Apache Maven 3.9.16 (' + 'a' * 40 + ')\nJava version: 17.0.20.1, vendor: Eclipse Adoptium\n'
               '[INFO] --- jar:3.4.1:jar (default-cli) @ module ---\n'
               '[INFO] --- jar:3.5.0:jar (default-jar) @ module ---\n')
        with self.assertRaisesRegex(ValueError, '실행 버전'):
            packager_evidence.linux_build(log, [self.gav])

    def test_lookalike_dependency_cannot_replace_declared_archiver(self):
        parts = ['<plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-jar-plugin</artifactId>',
                 '<version>3.4.1</version><dependencies>']
        for ga in ('elsewhere:maven-archiver', 'org.codehaus.plexus:plexus-archiver',
                   'org.apache.commons:commons-compress', 'org.codehaus.plexus:plexus-utils'):
            group, name = ga.split(':')
            parts.append(f'<dependency><groupId>{group}</groupId><artifactId>{name}</artifactId>'
                         '<type>jar</type><version>1.0</version></dependency>')
        xml = ET.fromstring(''.join(parts) + '</dependencies></plugin>')
        gav = 'org.apache.maven.plugins:maven-jar-plugin:3.4.1'
        with self.assertRaises(ValueError):
            packager_evidence.declarations(xml, gav)
        xml.find('dependencies/dependency/groupId').text = 'org.apache.maven'
        self.assertEqual(packager_evidence.declarations(xml, gav)['org.codehaus.plexus:plexus-utils'], '1.0')
        xml.find('dependencies').append(xml.findall('dependencies/dependency')[-1])
        with self.assertRaises(ValueError):
            packager_evidence.declarations(xml, gav)

    def test_same_version_repacked_utils_does_not_match_retained_bytes(self):
        base = self.root / 'org/codehaus/plexus/plexus-utils/4.0.1'
        base.mkdir(parents=True)
        with ZipFile(base / 'plexus-utils-4.0.1.jar', 'w') as archive:
            archive.writestr('META-INF/MANIFEST.MF', 'Manifest-Version: 1.0\nImplementation-Version: 4.0.1\n')
            archive.writestr('META-INF/maven/org.codehaus.plexus/plexus-utils/pom.properties',
                             'groupId=org.codehaus.plexus\nartifactId=plexus-utils\nversion=4.0.1\n')
            archive.writestr('Example.class', b'changed')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            packager_evidence.retained(self.root, 'org.codehaus.plexus:plexus-utils:4.0.1')

    def test_center_counts_once_without_claiming_loaded_tools(self):
        paths = {arm: self.jar(arm) for arm in ('center', 'a', 'b')}
        line = packager_evidence.evidence({self.gav: paths}, self.builds)
        gav = 'org.apache.maven.plugins:maven-jar-plugin:3.4.1'
        refs = {'3.4.1': {'gav': gav, 'created_by': 'Maven JAR Plugin 3.4.0'}}
        lines = {'line51': line, 'linux51': line}
        result = packager_evidence.center_summary(lines, refs)
        self.assertEqual(result['manifest_reference_matches'], {gav: 1})
        self.assertEqual(result['archives'], 1)
        self.assertIsNone(result['loaded_plugin'])
        self.assertIsNone(result['loaded_dependencies'])
        paths['center'] = self.jar('other', plugin='3.4.0')
        other = packager_evidence.evidence({self.gav: paths}, self.builds)
        self.assertEqual(packager_evidence.center_summary({'line51': other}, refs)['unmatched'], 1)
        with self.assertRaisesRegex(ValueError, '센터 파일'):
            packager_evidence.center_summary({**lines, 'linux51': other}, refs)
