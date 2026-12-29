import hashlib
import json
import tempfile
import unittest
import warnings
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from tools import artifact_trace, phase2, provenance, sbom


def jar_bytes(payload):
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        archive.writestr(ZipInfo('resource'), payload)
    return output.getvalue()


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ArtifactTraceTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.war = Path(work.name) / 'private-sample.war'
        self.source = Path(work.name) / 'private-test-sbom.json'

    def package(self, *entries):
        with ZipFile(self.war, 'w') as archive:
            for name, data in entries:
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)

    def resolved(self, line, *external):
        managed = next(doc for key, doc in sbom.managed(phase2.ROOT) if key == line)
        pin = next(item for item in managed['components'] if item['name'] == 'spring-core')
        core = sbom.library(pin['group'], pin['name'], pin['version'])
        core['hashes'] = pin['hashes']
        doc = sbom.document(line, 'verification-resolved', 'build', {}, [core, *external])
        self.source.write_bytes(provenance.encode(doc))
        return managed, core

    def test_exact_artifact_and_both_inventories_are_bound_without_local_paths(self):
        data = jar_bytes('observed')
        external = sbom.library('example', 'sample', '1.0+build', 'jdk8')
        external['hashes'] = sbom.hashes(digest(data))
        self.package(('WEB-INF/lib/renamed.jar', data), ('WEB-INF/classes/data.jar', data),
                     ('WEB-INF/lib/subdir/ignored.jar', data), ('WEB-INF/web.xml', '<web-app/>'))
        for line in phase2.CURRENT:
            with self.subTest(line=line):
                managed, core = self.resolved(line, external)
                receipt = artifact_trace.trace(self.war, line, self.source)
                self.assertEqual(receipt['war'], provenance.fingerprint(self.war.read_bytes()))
                self.assertEqual(receipt['verification_resolved']['sha256'], digest(self.source.read_bytes()))
                raw = (json.dumps(managed, ensure_ascii=False, indent=2) + '\n').encode()
                self.assertEqual(receipt['managed']['sha256'], digest(raw))
                self.assertEqual(receipt['verification_resolved']['not_observed'],
                                 [{'purl': core['purl'], 'sha256': core['hashes'][0]['content']}])
                row, = receipt['libraries']
                self.assertEqual(row['path'], 'WEB-INF/lib/renamed.jar')
                self.assertEqual((row['bytes'], row['sha256']), (len(data), digest(data)))
                self.assertEqual(row['verification_resolved'], [external['purl']])
                self.assertEqual(row['managed'], [])
                self.assertNotIn('private-', provenance.encode(receipt).decode())

    def test_different_bodies_with_identical_names_are_not_matches(self):
        external = sbom.library('example', 'sample', '1.0+build', 'jdk8')
        external['hashes'] = sbom.hashes(digest(jar_bytes('before')))
        self.resolved('4.3.2', external)
        self.package(('WEB-INF/lib/sample-1.0+build-jdk8.jar', jar_bytes('after')))
        receipt = artifact_trace.trace(self.war, '4.3.2', self.source)
        row, = receipt['libraries']
        self.assertEqual(row['verification_resolved'], [])
        self.assertEqual(row['filename_conflicts'], [{'purl': external['purl'], 'inventory': 'verification_resolved',
                                                      'sha256': external['hashes'][0]['content']}])
        self.assertEqual(receipt['summary']['neither'], 1)

    def test_shared_hash_keeps_all_coordinates_and_repeated_files_count_per_path(self):
        shared, pin, test = (jar_bytes(name) for name in ('shared', 'pin', 'test'))
        self.package(('WEB-INF/lib/z.jar', shared), ('WEB-INF/lib/b.jar', pin),
                     ('WEB-INF/lib/c.jar', test), ('WEB-INF/lib/a.JAR', shared))
        _, libraries = artifact_trace.inspect_war(self.war)
        purls = [sbom.library('example', name, '1')['purl'] for name in ('a', 'b', 'c', 'z')]
        verification = {purls[3]: digest(shared), purls[2]: digest(test), purls[0]: digest(shared)}
        managed = {purls[0]: digest(shared), purls[1]: digest(pin)}
        result = artifact_trace.compare(libraries, verification, managed)
        self.assertEqual(result['summary'], {'jars': 4, 'both': 2, 'managed_only': 1, 'verification_only': 1,
                                             'neither': 0, 'filename_conflicts': 0})
        first, *_, last = result['libraries']
        self.assertEqual(first['path'], 'WEB-INF/lib/a.JAR')
        self.assertEqual(first['verification_resolved'], [purls[0], purls[3]])
        self.assertEqual(last['managed'], [purls[0]])
        self.assertEqual(result['managed']['not_observed'], [])
        self.assertEqual(result['verification_resolved']['not_observed'], [])

    def test_repacking_changes_war_digest_not_library_identity(self):
        jar = ('WEB-INF/lib/one.jar', jar_bytes('same'))
        self.package(jar, ('index.jsp', 'one'))
        before, libraries = artifact_trace.inspect_war(self.war)
        self.package(('index.jsp', 'two'), jar)
        after, repacked = artifact_trace.inspect_war(self.war)
        self.assertNotEqual(before['sha256'], after['sha256'])
        self.assertEqual(libraries, repacked)

    def test_wrong_line_managed_document_or_changed_reference_cannot_issue_receipt(self):
        self.package(('WEB-INF/lib/one.jar', jar_bytes('same')))
        managed, core = self.resolved('4.3.2')
        with self.assertRaisesRegex(ValueError, '검증 빌드 목록'):
            artifact_trace.trace(self.war, '5.1.0-Beta-2', self.source)
        self.source.write_bytes(provenance.encode(managed))
        with self.assertRaisesRegex(ValueError, '검증 빌드 목록'):
            artifact_trace.trace(self.war, '4.3.2', self.source)
        core['hashes'] = sbom.hashes('0' * 64)
        self.source.write_bytes(provenance.encode(sbom.document('4.3.2', 'verification-resolved', 'build', {}, [core])))
        with self.assertRaisesRegex(ValueError, 'SHA-256 불일치'):
            artifact_trace.trace(self.war, '4.3.2', self.source)

    def test_duplicate_or_ambiguous_archive_paths_cannot_hide_jar_bytes(self):
        good = 'WEB-INF/lib/a.jar', jar_bytes('first')
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', 'Duplicate name:', UserWarning)
            self.package(good, (good[0], jar_bytes('second')))
        with self.assertRaisesRegex(ValueError, '중복'):
            artifact_trace.inspect_war(self.war)
        self.package(good, ('WEB-INF/lib/../lib/a.jar', jar_bytes('second')))
        with self.assertRaisesRegex(ValueError, '경로'):
            artifact_trace.inspect_war(self.war)

    def test_missing_or_invalid_packaged_jar_is_not_an_empty_success(self):
        self.package(('WEB-INF/lib-provided/ignored.jar', jar_bytes('elsewhere')))
        with self.assertRaisesRegex(ValueError, 'JAR이 없습니다'):
            artifact_trace.inspect_war(self.war)
        self.package(('WEB-INF/lib/invalid.jar', b'not a jar'))
        with self.assertRaises(BadZipFile):
            artifact_trace.inspect_war(self.war)
