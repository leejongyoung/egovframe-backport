import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from zipfile import ZipFile

from tests.test_portal_dependencies import make_run
from tools import provenance
from verification.transition.portal import run, sbom


CREATED = '2026-12-29T09:30:00Z'
TRIALS = ('access', 'security', 'crypto', 'logging')


def _jar(work, phase, group, artifact, version):
    repository = work.parent / phase / 'repository'
    path = repository.joinpath(*group.split('.'), artifact, version, f'{artifact}-{version}.jar')
    path.parent.mkdir(parents=True)
    with ZipFile(path, 'w') as jar:
        jar.writestr('version', phase + path.name)
    with (work / phase / 'portal/target/classpath.txt').open('a', encoding='utf-8') as cp:
        cp.write(os.pathsep + str(path))
    return path


def add_portal_inputs(run_dir, phase):
    """스타터를 포장한 WAR에 포털 POM과 시험 경로 전용 컨테이너 입력을 보탠다."""
    with ZipFile(run_dir / phase / 'portal/target/portal-1.war', 'a') as war:
        war.write(run.HERE / 'pom.xml', 'META-INF/maven/org.egovframe.backport/portal/pom.xml')
    tomcat = '10.1.55' if phase == 'baseline' else '11.0.30'
    for name in ('core', 'el', 'websocket'):
        _jar(run_dir, phase, 'org.apache.tomcat.embed', 'tomcat-embed-' + name, tomcat)
    modules = ['starter-tomcat']
    if phase == 'migrated':
        modules.extend(('starter-tomcat-runtime', 'tomcat', 'web-server'))
    for module in modules:
        _jar(run_dir, phase, 'org.springframework.boot', 'spring-boot-' + module, run.PHASES[phase])


class PortalSbomTest(unittest.TestCase):
    def setUp(self):
        sbom.ROOT.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=sbom.ROOT)
        self.addCleanup(temp.cleanup)
        self.source = make_run(Path(temp.name))
        for phase in run.PHASES:
            with ZipFile(self.source / phase / 'portal/target/portal-1.war', 'a') as war:
                for name in TRIALS:
                    jar = _jar(self.source, phase, 'org.egovframe.backport', 'trial-' + name, '1')
                    war.write(jar, 'WEB-INF/lib/' + jar.name)
            add_portal_inputs(self.source, phase)
        self.output = self.source.parent / 'bundle'
        self.war = self.source / 'migrated/portal/target/portal-1.war'

    def cli(self, action, created=CREATED):
        self.stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(self.stderr):
            return sbom.main(['--run', str(self.source), '--created', created, action, str(self.output)])

    def reject(self, action='--verify', created=CREATED):
        with self.assertRaises(SystemExit) as error:
            self.cli(action, created)
        self.assertEqual(error.exception.code, 1)

    def test_packaged_classifier_not_test_classpath_and_war_contains_jar(self):
        files = sbom.documents(self.source, 'migrated', CREATED)
        bom = json.loads(files[sbom.CDX])
        doc = json.loads(files[sbom.SPDX])
        receipt = json.loads(files[sbom.RECEIPT])
        subject = 'pkg:maven/org.egovframe.backport/portal@1?type=war'
        trials = {f'pkg:maven/org.egovframe.backport/trial-{name}@1': f'WEB-INF/lib/trial-{name}-1.jar'
                  for name in TRIALS}
        paths = {**trials, 'pkg:maven/org.example/lib@1?classifier=linux-x86_64': 'WEB-INF/lib/a.jar'}
        with ZipFile(self.war) as archive:
            expected = {purl: hashlib.sha256(archive.read(path)).hexdigest() for purl, path in paths.items()}
        expected[subject] = hashlib.sha256(self.war.read_bytes()).hexdigest()
        root = bom['metadata']['component']
        self.assertEqual(root['type'], 'application')
        self.assertCountEqual([(item['purl'], item['hashes'][0]['content']) for item in [root, *bom['components']]],
                              expected.items())
        self.assertEqual(bom['dependencies'], [{'ref': subject, 'dependsOn': sorted(paths)}])
        packages = {p['externalRefs'][0]['referenceLocator']: p for p in doc['packages']}
        self.assertCountEqual([(p['externalRefs'][0]['referenceLocator'], p['checksums'][0]['checksumValue'])
                               for p in doc['packages']], expected.items())
        war_id = packages[subject]['SPDXID']
        edges = [(doc['SPDXID'], 'DESCRIBES', war_id, None)]
        for jar in bom['components']:
            purl = jar['purl']
            self.assertEqual(jar['scope'], 'required')
            self.assertEqual(jar['evidence']['occurrences'], [{'location': paths[purl]}])
            self.assertEqual(jar.get('properties', []),
                             [{'name': 'egov:directStarter', 'value': 'true'}] if purl in trials else [])
            self.assertEqual(packages[purl]['sourceInfo'], paths[purl])
            target = packages[purl]['SPDXID']
            edges.append((war_id, 'CONTAINS', target, None))
            edges.append((war_id, 'DEPENDS_ON', target, sbom.DIRECT if purl in trials else None))
        self.assertCountEqual([(r['spdxElementId'], r['relationshipType'], r['relatedSpdxElement'], r.get('comment'))
                               for r in doc['relationships']], edges)
        self.assertCountEqual(receipt['direct_starters'],
                              [{'purl': p, 'path': path, 'sha256': expected[p]} for p, path in trials.items()])
        excluded = []
        for path in self.container_paths():
            group = 'org.springframework.boot' if path.name.startswith('spring-') else 'org.apache.tomcat.embed'
            excluded.append({'purl': f'pkg:maven/{group}/{path.parent.parent.name}@{path.parent.name}',
                             'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        self.assertCountEqual(receipt['excluded_container'], excluded)
        self.assertEqual(receipt['subject'], {'purl': subject, 'sha256': expected[subject]})
        self.assertEqual(receipt['files'], {k: provenance.fingerprint(files[k]) for k in (sbom.CDX, sbom.SPDX)})
        self.assertIn(receipt['files'][sbom.CDX]['sha256'], doc['comment'])

    def container_paths(self):
        entries = self.war.with_name('classpath.txt').read_text().split(os.pathsep)
        return [Path(entry) for entry in entries if 'tomcat' in Path(entry).name or 'web-server' in Path(entry).name]

    def test_renamed_provided_jar_is_still_detected_inside_war(self):
        with ZipFile(self.war, 'a') as archive:
            archive.write(self.container_paths()[0], 'WEB-INF/lib/other.jar')
        self.reject('--output')
        self.assertIn('컨테이너 제공', self.stderr.getvalue())
        self.assertFalse(self.output.exists())

    def test_excluded_container_bytes_are_rechecked_even_when_the_war_does_not_change(self):
        self.cli('--output')
        container = self.container_paths()[0]
        with ZipFile(container, 'a') as jar:
            jar.writestr('extra', b'changed')
        self.reject()
        self.assertIn('receipt.json', self.stderr.getvalue())

    def test_missing_provided_jar_is_not_proof_of_exclusion(self):
        cp = self.war.with_name('classpath.txt')
        entries = cp.read_text().split(os.pathsep)
        entries.remove(str(self.container_paths()[0]))
        cp.write_text(os.pathsep.join(entries))
        self.reject('--output')
        self.assertIn('시험 경로 전용 컨테이너', self.stderr.getvalue())

    def test_missing_trial_jar_or_non_direct_pom_declaration_is_rejected(self):
        with ZipFile(self.war) as archive:
            entries = {path: archive.read(path) for path in archive.namelist()}
        for change in ('packaging', 'direct'):
            with self.subTest(change=change):
                with ZipFile(self.war, 'w') as archive:
                    for path, raw in entries.items():
                        if change == 'packaging' and path == 'WEB-INF/lib/trial-access-1.jar':
                            continue
                        if change == 'direct' and path == sbom.POM:
                            raw = raw.replace(b'trial-access', b'other-access')
                        archive.writestr(path, raw)
                self.reject('--output')
                self.assertIn('스타터', self.stderr.getvalue())

    def test_replay_requires_same_phase_timestamp_and_war_not_just_jar(self):
        self.assertEqual(self.cli('--output'), 0)
        self.reject('--output')
        self.assertEqual(self.cli('--verify'), 0)
        self.reject(created='2026-12-29T09:30:01Z')
        path = self.output / 'migrated' / sbom.CDX
        original = path.read_bytes()
        path.write_bytes((self.output / 'baseline' / sbom.CDX).read_bytes())
        self.reject()
        path.write_bytes(original)
        with ZipFile(self.war, 'a') as archive:
            archive.writestr('index.html', 'changed')
        self.reject()

    def test_rehashed_disagreements_are_diagnosed_not_repaired(self):
        self.cli('--output')
        folder = self.output / 'baseline'
        originals = {path.name: path.read_bytes() for path in folder.iterdir()}
        for change, reason in [('purl', '식별자'), ('checksum', 'SHA-256'), ('path', '내장 경로'),
                               ('duplicate', '식별자'), ('missing', '구성 누락'),
                               ('contains', '포함 관계'), ('depends', '포함 관계'),
                               ('dangling', '포함 관계'), ('repeated', '포함 관계'),
                               ('repoint', '포함 관계'), ('swap-direct', '포함 관계'),
                               ('duplicate-purl', 'PURL 중복'), ('marker', '직접 스타터'),
                               ('cdx-repoint', 'WAR 의존 관계'), ('cdx', 'WAR 의존 관계')]:
            with self.subTest(change=change):
                bom = json.loads(originals[sbom.CDX])
                doc = json.loads(originals[sbom.SPDX])
                receipt = json.loads(originals[sbom.RECEIPT])
                war, jar, other = doc['packages'][:3]
                edge = next(r for r in doc['relationships'] if r['relationshipType'] == 'DEPENDS_ON')
                if change == 'purl':
                    jar['externalRefs'][0]['referenceLocator'] = 'pkg:maven/org.example/lib@1'
                elif change == 'checksum':
                    jar['checksums'][0]['checksumValue'] = war['checksums'][0]['checksumValue']
                elif change == 'path':
                    jar['sourceInfo'] = 'WEB-INF/lib/other.jar'
                elif change == 'duplicate':
                    jar['SPDXID'] = war['SPDXID']
                elif change == 'missing':
                    doc['packages'].remove(jar)
                elif change == 'contains':
                    doc['relationships'] = [r for r in doc['relationships'] if r['relationshipType'] != 'CONTAINS']
                elif change == 'depends':
                    edge['spdxElementId'], edge['relatedSpdxElement'] = jar['SPDXID'], war['SPDXID']
                elif change == 'dangling':
                    edge['relatedSpdxElement'] = 'SPDXRef-Unknown'
                elif change == 'repeated':
                    doc['relationships'].append(edge)
                elif change == 'repoint':
                    edge['relatedSpdxElement'] = other['SPDXID']
                elif change == 'swap-direct':
                    ordinary = next(r for r in doc['relationships']
                                    if r['relationshipType'] == 'DEPENDS_ON' and 'comment' not in r)
                    edge['relatedSpdxElement'], ordinary['relatedSpdxElement'] = (
                        ordinary['relatedSpdxElement'], edge['relatedSpdxElement'])
                elif change == 'duplicate-purl':
                    bom['components'][1]['purl'] = bom['components'][0]['purl']
                elif change == 'marker':
                    del bom['components'][0]['properties']
                elif change == 'cdx-repoint':
                    targets = bom['dependencies'][0]['dependsOn']
                    targets[0] = targets[1]
                else:
                    bom['dependencies'][0]['dependsOn'] *= 2
                for name, data in ((sbom.CDX, bom), (sbom.SPDX, doc)):
                    raw = provenance.encode(data)
                    (folder / name).write_bytes(raw)
                    receipt['files'][name] = provenance.fingerprint(raw)
                (folder / sbom.RECEIPT).write_bytes(provenance.encode(receipt))
                self.reject()
                self.assertIn(reason, self.stderr.getvalue())
                self.assertEqual((folder / sbom.SPDX).read_bytes(), raw)

    def test_agreeing_documents_with_wrong_jar_hash_fail_war_replay(self):
        self.cli('--output')
        folder = self.output / 'baseline'
        for name in (sbom.CDX, sbom.SPDX):
            path = folder / name
            data = json.loads(path.read_bytes())
            if name == sbom.CDX:
                data['components'][0]['hashes'][0]['content'] = '0' * 64
            else:
                data['packages'][1]['checksums'][0]['checksumValue'] = '0' * 64
            path.write_bytes(provenance.encode(data))
        self.reject()
        self.assertIn('WAR에서 재계산', self.stderr.getvalue())

    def test_no_partial_output_on_non_utc_time_or_corrupt_second_war(self):
        self.reject('--output', '2026-12-29T09:30:00+00:00')
        self.war.write_bytes(b'incomplete')
        self.reject('--output')
        self.assertFalse(self.output.exists())

    def test_no_extra_or_redirected_evidence(self):
        self.cli('--output')
        receipt = self.output / 'baseline' / sbom.RECEIPT
        extra = receipt.with_name('copy.json')
        extra.write_bytes(receipt.read_bytes())
        self.reject()
        original = extra.rename(self.output.parent / 'original.json')
        receipt.unlink()
        receipt.symlink_to(original)
        self.reject()
