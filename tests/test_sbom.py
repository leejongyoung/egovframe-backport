import hashlib
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.sbom import managed, managed_library, resolved


class SbomTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_tag_membership_not_suffix_selects_modules_without_optional_ledgers(self):
        directory = self.root / 'artifacts'
        directory.mkdir()
        (directory / 'releases.csv').write_text(
            'tag,commit,sha256\n'
            f'v4.3.1-Final,{"1" * 40},{"a" * 64}\n'
            f'v4.3.2-Final,{"2" * 40},{"b" * 64}\n'
            f'v5.1.0-Beta,{"3" * 40},{"c" * 64}\n'
            f'v5.1.0-Beta-2,{"4" * 40},{"d" * 64}\n', encoding='utf-8')
        (directory / 'coordinates.csv').write_text(
            'group,artifact,version,tags\n'
            'org.example,old,1.0.0-egov.1,v5.1.0-Beta\n'
            'org.example,carried,1.0.0-egov.1,v4.3.1-Final;v4.3.2-Final\n'
            'org.example,project-bom,2.0.0-egov.2,v5.1.0-Beta-2\n'
            'org.example,latest,2.0.0-egov.2,v5.1.0-Beta-2\n', encoding='utf-8')
        inventories = dict(managed(self.root))
        carried, = inventories['4.3.2']['components']
        latest, = inventories['5.1.0-Beta-2']['components']
        self.assertEqual(carried['purl'], 'pkg:maven/org.example/carried@1.0.0-egov.1')
        self.assertNotIn('hashes', carried)
        self.assertEqual(latest['name'], 'latest')
        self.assertEqual(latest['scope'], 'excluded')
        self.assertIn({'name': 'egov:runtime:commit', 'value': '4' * 40},
                      inventories['5.1.0-Beta-2']['metadata']['properties'])

    def test_pom_digest_never_substitutes_for_missing_jar(self):
        pom = {'status': 'found', 'sha256': 'a' * 64, 'url': 'https://example.org/core.pom',
               'license': 'License A;License B', 'license_url': ';https://example.org/B', 'scm': ''}
        jar = {'status': 'missing', 'sha256': '', 'url': 'https://example.org/core.jar'}
        item = managed_library(('org.example', 'core', '1.0.0-egov.1'), jar, pom)
        self.assertNotIn('hashes', item)
        refs = {ref['type']: ref for ref in item['externalReferences']}
        self.assertNotIn('distribution', refs)
        self.assertEqual(refs['build-meta']['hashes'][0]['content'], 'a' * 64)
        first, second = item['licenses']
        self.assertNotIn('url', first['license'])
        self.assertEqual(second['license']['url'], 'https://example.org/B')
        self.assertEqual(second['license']['acknowledgement'], 'declared')

    def test_classpath_hashes_only_listed_jars_and_omits_paths(self):
        repo = self.root / 'private-cache'
        folder = repo / 'org/example/core/1.0+build'
        folder.mkdir(parents=True)
        jar, tests, unused = [folder / f'core-1.0+build{suffix}.jar' for suffix in ('', '-tests', '-sources')]
        for path in (jar, tests, unused):
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr(zipfile.ZipInfo('file'), path.name)
        classpath = self.root / 'classpath.txt'
        classpath.write_text(os.pathsep.join(map(str, (tests, jar, jar))), encoding='utf-8')
        bom = resolved('4.3.2', classpath, repo)
        self.assertNotIn('private-cache', json.dumps(bom))
        self.assertEqual({c['purl']: c['hashes'][0]['content'] for c in bom['components']}, {
            'pkg:maven/org.example/core@1.0%2Bbuild': hashlib.sha256(jar.read_bytes()).hexdigest(),
            'pkg:maven/org.example/core@1.0%2Bbuild?classifier=tests': hashlib.sha256(tests.read_bytes()).hexdigest(),
        })
        classpath.write_text(f'{jar}\n{tests}\n', encoding='utf-8')
        self.assertEqual(bom, resolved('4.3.2', classpath, repo))

    def test_wrong_release_and_replaced_managed_jar_cannot_be_reported_as_verified(self):
        repo = self.root / 'repo'
        version = '5.3.39-egov.2'
        jar = repo / 'org/springframework/spring-core' / version / f'spring-core-{version}.jar'
        jar.parent.mkdir(parents=True)
        with zipfile.ZipFile(jar, 'w') as archive:
            archive.writestr(zipfile.ZipInfo('different'), b'not the observed release')
        classpath = self.root / 'classpath.txt'
        classpath.write_text(str(jar), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '관리 좌표'):
            resolved('5.1.0-Beta-2', classpath, repo)
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            resolved('4.3.2', classpath, repo)

    def test_rejects_jar_outside_explicit_repository(self):
        repo = self.root / 'repo'
        repo.mkdir()
        other = self.root / 'private/example/core/1/core-1.jar'
        other.parent.mkdir(parents=True)
        with zipfile.ZipFile(other, 'w') as archive:
            archive.writestr(zipfile.ZipInfo('file'), b'data')
        classpath = self.root / 'classpath.txt'
        classpath.write_text(str(other), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '저장소'):
            resolved('4.3.2', classpath, repo)
