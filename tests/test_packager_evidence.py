import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools import packager_evidence


class PackagerEvidenceTest(unittest.TestCase):
    gav = 'org.example:module:5.1.0'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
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
        base = self.root / 'org/apache/maven/plugins/maven-jar-plugin/3.4.1'
        base.mkdir(parents=True)
        parts = ['<plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-jar-plugin</artifactId>',
                 '<version>3.4.1</version><dependencies>']
        for ga in ('elsewhere:maven-archiver', 'org.codehaus.plexus:plexus-archiver',
                   'org.apache.commons:commons-compress'):
            group, name = ga.split(':')
            parts.append(f'<dependency><groupId>{group}</groupId><artifactId>{name}</artifactId>'
                         '<version>1.0</version></dependency>')
        with ZipFile(base / 'maven-jar-plugin-3.4.1.jar', 'w') as archive:
            archive.writestr('META-INF/maven/plugin.xml', ''.join(parts) + '</dependencies></plugin>')
        with self.assertRaises(ValueError):
            packager_evidence.descriptor(self.root, '3.4.1')
