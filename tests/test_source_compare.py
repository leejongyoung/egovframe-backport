import hashlib
import json
import tempfile
import unittest
import warnings
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from tools import cache, source_compare


class SourceCompareTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.module = self.root / 'module'
        self.jar = self.root / 'example-sources.jar'
        self.output = self.root / 'results/report.json'

    def file(self, relative, data):
        path = self.module / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def archive(self, *pairs):
        with ZipFile(self.jar, 'w', compression=ZIP_DEFLATED) as archive:
            for name, data in pairs:
                archive.writestr(name, data)

    def run_cli(self, output):
        source_compare.main(['--module', str(self.module), '--sources', str(self.jar), '--output', str(output)])

    def test_paths_not_basenames_drive_classification_and_cli_digests(self):
        self.file('src/main/java/a/One.java', b'old\n')
        self.file('src/main/java/b/One.java', b'old\n')
        self.file('src/main/java/b/package.html', b'')
        self.file('src/main/resources/META-INF/taglib.tld', b'\xff')
        self.file('src/test/java/c/One.java', b'new')
        self.file('target/classes/a/One.class', b'compiled')
        self.archive(('c/One.java', b'new'), ('b/package.html', b''), ('a/One.java', b'old\r\n'),
                     ('META-INF/taglib.tld', b'\xff'))
        self.run_cli(self.output)
        report = json.loads(self.output.read_text(encoding='utf-8'))
        self.assertEqual({'equal': 2, 'changed': 1, 'missing': 1, 'extra': 1}, report['counts'])
        self.assertEqual(hashlib.sha256(self.jar.read_bytes()).hexdigest(), report['sources_sha256'])
        files = report['files']
        self.assertEqual(['META-INF/taglib.tld', 'a/One.java', 'b/One.java', 'b/package.html', 'c/One.java'],
                         list(files))
        self.assertEqual({'status': 'changed', 'git_path': 'src/main/java/a/One.java',
                          'git_sha256': hashlib.sha256(b'old\n').hexdigest(),
                          'sources_sha256': hashlib.sha256(b'old\r\n').hexdigest()}, files['a/One.java'])
        self.assertEqual('equal', files['b/package.html']['status'])
        self.assertEqual('src/main/resources/META-INF/taglib.tld', files['META-INF/taglib.tld']['git_path'])
        self.assertEqual('missing', files['b/One.java']['status'])
        self.assertIsNone(files['b/One.java']['sources_sha256'])
        self.assertEqual('extra', files['c/One.java']['status'])
        self.assertIsNone(files['c/One.java']['git_sha256'])

    def test_resource_only_module_preserves_non_generated_meta_inf(self):
        self.file('src/main/resources/META-INF/spring.handlers', b'x')
        self.archive(('META-INF/', b''), ('META-INF/MANIFEST.MF', b'generated'),
                     ('META-INF/maven/g/a/pom.xml', b'pom'), ('META-INF/maven/g/a/pom.properties', b'id'),
                     ('META-INF/spring.handlers', b'x'), ('META-INF/services/service', b'y'),
                     ('META-INF/maven/g/a/config.xml', b'z'), ('org/validation/FieldChecks.java', b'source'))
        result = source_compare.compare(self.module, self.jar)
        self.assertEqual(['META-INF/MANIFEST.MF', 'META-INF/maven/g/a/pom.properties',
                          'META-INF/maven/g/a/pom.xml'], result['metadata'])
        self.assertEqual({'equal': 1, 'changed': 0, 'missing': 0, 'extra': 3}, result['counts'])
        self.assertEqual('extra', result['files']['org/validation/FieldChecks.java']['status'])

    def test_explicit_manifest_is_compared_not_filtered_as_generated(self):
        self.file('src/main/resources/META-INF/MANIFEST.MF', b'custom')
        self.archive(('META-INF/MANIFEST.MF', b'generated'))
        result = source_compare.compare(self.module, self.jar)
        self.assertEqual('changed', result['files']['META-INF/MANIFEST.MF']['status'])

    def test_duplicate_in_jar_fails_even_for_excluded_metadata(self):
        self.file('src/main/java/Foo.java', b'original')
        for name in ('Foo.java', 'META-INF/MANIFEST.MF'):
            with self.subTest(name=name), warnings.catch_warnings():
                warnings.filterwarnings('ignore', message='Duplicate name:', category=UserWarning)
                self.archive((name, b'old'), (name, b'original'))
                with self.assertRaisesRegex(ValueError, '중복'):
                    source_compare.compare(self.module, self.jar)

    def test_duplicate_git_paths_across_source_roots_are_ambiguous_even_when_equal(self):
        self.file('src/main/java/p/package.html', b'')
        self.file('src/main/resources/p/package.html', b'')
        self.archive(('p/package.html', b''))
        with self.assertRaisesRegex(ValueError, '중복'):
            source_compare.compare(self.module, self.jar)

    def test_noncanonical_members_cannot_alias_a_compared_file(self):
        self.file('src/main/java/p/Foo.java', b'')
        for name in ('p/../p/Foo.java', '/p/Foo.java', 'p//Foo.java', 'p/./Foo.java', 'p\\Foo.java'):
            with self.subTest(name=name):
                self.archive((name, b'x'))
                with self.assertRaisesRegex(ValueError, '경로'):
                    source_compare.compare(self.module, self.jar)

    def test_incorrect_module_root_does_not_report_every_file_as_extra(self):
        self.file('src/test/java/OnlyTest.java', b'')
        self.archive(('Foo.java', b'x'))
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            self.run_cli(self.output)
        self.assertEqual(1, error.exception.code)
        self.assertFalse(self.output.exists())

    def test_beta_matches_only_complete_trees_and_preserves_ambiguity(self):
        self.archive(('Foo.java', b'new'), ('Bar.java', b'unchanged'))
        gav = ('org.egovframe.rte', 'example', '5.1.0')
        pin = cache.Pin(gav, cache.SOURCE_JAR, hashlib.sha256(self.jar.read_bytes()).hexdigest(),
                        self.jar.stat().st_size)
        first, second = source_compare.BETAS
        files = {name: ('src/main/java/' + name, hashlib.sha256(data).hexdigest())
                 for name, data in [('Foo.java', b'new'), ('Bar.java', b'unchanged')]}
        trees = {tag: {gav: ('example', files.copy())} for tag in (first, second)}
        self.assertEqual([first, second], source_compare.beta_module(self.jar, pin, trees)['matches'])
        old = trees[first][gav][1]
        old['Foo.java'] = ('src/main/java/Foo.java', hashlib.sha256(b'old').hexdigest())
        report = source_compare.beta_module(self.jar, pin, trees)
        self.assertEqual([second], report['matches'])
        self.assertEqual('changed', report['tags'][first]['files']['Foo.java']['status'])
        old.pop('Foo.java')
        trees[second][gav][1]['Gone.java'] = ('src/main/java/Gone.java', hashlib.sha256(b'gone').hexdigest())
        report = source_compare.beta_module(self.jar, pin, trees)
        self.assertEqual([], report['matches'])
        self.assertEqual('extra', report['tags'][first]['files']['Foo.java']['status'])
        self.assertEqual('missing', report['tags'][second]['files']['Gone.java']['status'])
        self.archive(('Foo.java', b'old'), ('Bar.java', b'unchanged'))
        with self.assertRaisesRegex(ValueError, '원장 불일치'):
            source_compare.beta_module(self.jar, pin, trees)

    def test_beta_publication_keeps_conflicting_missing_and_indistinguishable_roles_separate(self):
        gav = ('org.egovframe.rte', 'example', '5.1.0')
        key = ':'.join(gav)
        first, second = source_compare.BETAS
        old, new = b'<project><!--old--></project>', b'<project><!--new--></project>'
        descriptors = {tag: {gav: ('example/pom.xml', 'jar', hashlib.sha256(raw).hexdigest())}
                       for tag, raw in ((first, old), (second, new))}
        pins = {}
        repository = self.root.resolve()

        def publish(suffix, pom):
            path = repository / cache.Pin(gav, suffix, '').relative
            path.parent.mkdir(parents=True, exist_ok=True)
            with ZipFile(path, 'w') as archive:
                archive.writestr('Foo.java' if suffix == cache.SOURCE_JAR else 'Foo.class', b'content')
                if pom is not None:
                    archive.writestr('META-INF/maven/org.egovframe.rte/example/pom.xml', pom)
            pins[gav, suffix] = cache.Pin(gav, suffix, hashlib.sha256(path.read_bytes()).hexdigest(),
                                          path.stat().st_size)
            return path

        def row(*matches):
            modules = {key: {'matches': matches}}
            result = source_compare.publications(descriptors, modules, pins, repository, ())
            return result['coordinates'][key]

        publish(cache.SOURCE_JAR, new)
        publish('.jar', old)
        conflict = row(second)
        self.assertEqual({'source_tree': 'Beta-2', 'source_pom': 'Beta-2', 'binary_pom': 'Beta',
                          'pom': 'missing'}, conflict['roles'])
        self.assertEqual('contradictory', conflict['joint'])
        publish('.jar', None)
        self.assertEqual('missing', row(second)['joint'])
        binary = publish('.jar', new)
        self.assertEqual('contradictory', row(first)['joint'])
        self.assertEqual('neither', row()['joint'])
        self.assertEqual('Beta-2', row(first, second)['joint'])
        descriptors[first] = descriptors[second]
        self.assertEqual('both', row(first, second)['joint'])
        binary.unlink()
        missing = row(first, second)
        self.assertEqual('missing', missing['joint'])
        self.assertEqual('cache-missing', missing['files']['binary']['status'])

    def test_beta_parent_has_no_jar_roles_and_local_install_is_not_a_publication(self):
        gav = ('org.egovframe.rte', 'parent', '5.1.0')
        repository = self.root.resolve()
        pom = repository / cache.Pin(gav, '.pom', '').relative
        pom.parent.mkdir(parents=True)
        pom.write_bytes(b'<project/>')
        marker = pom.with_name('_remote.repositories')
        descriptors = {tag: {gav: ('pom.xml', 'pom', hashlib.sha256(pom.read_bytes()).hexdigest())}
                       for tag in source_compare.BETAS}
        for origin, status in (('', 'missing'), ('egovframe', 'both')):
            marker.write_text(f'{pom.name}>{origin}=\n', encoding='utf-8')
            result = source_compare.publications(descriptors, {}, {}, repository, (repository,))
            self.assertEqual({'pom': {status: 1}, 'pom_joint': {status: 1}}, result['counts'])

    def test_output_cannot_overwrite_an_input(self):
        git = self.file('src/main/java/Foo.java', b'original')
        self.archive(('Foo.java', b'different'))
        for path in (git, self.jar):
            with self.subTest(path=path):
                original = path.read_bytes()
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    self.run_cli(path)
                self.assertEqual(original, path.read_bytes())
