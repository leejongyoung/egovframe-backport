import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools import provenance
from tools.sbom import sha256
from verification.transition.portal import run, sbom, statement
from verification.transition.starters import run as starters


class PortalStatementTests(unittest.TestCase):
    def setUp(self):
        statement.ROOT.mkdir(parents=True, exist_ok=True)
        temp = TemporaryDirectory(dir=statement.ROOT)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.work = self.root / 'run-test'
        self.inventory = self.root / 'sbom'
        self.runs = []
        self.packages = {}

    def package(self, *, group=run.GROUP):
        for phase in run.PHASES:
            target = self.work / phase / 'portal/target'
            target.mkdir(parents=True)
            repository = self.root / phase / 'repository'
            war = target / 'portal-1.war'
            self.packages[phase] = {}
            paths = []
            with ZipFile(war, 'w') as archive:
                for name in starters.SOURCES:
                    jar = repository / group / f'trial-{name}/1/trial-{name}-1.jar'
                    jar.parent.mkdir(parents=True)
                    with ZipFile(jar, 'w') as lib:
                        lib.write(starters.HERE / name / 'pom.xml',
                                  f'META-INF/maven/org.egovframe.backport/trial-{name}/pom.xml')
                        lib.writestr('phase', phase)
                    paths.append(str(jar))
                    self.packages[phase][name] = sha256(jar)
                    archive.write(jar, 'WEB-INF/lib/' + jar.name)
            (target / 'classpath.txt').write_text(os.pathsep.join(paths), encoding='utf-8')
            self.runs.append({'phase': phase, 'war_sha256': sha256(war)})
            folder = self.inventory / phase
            folder.mkdir(parents=True)
            for name, raw in sbom.documents(self.work, phase, '2026-12-29T00:00:00Z').items():
                (folder / name).write_bytes(raw)

    def check(self):
        return statement.checked_inventory(self.work, self.inventory, self.runs, self.packages)

    def test_rejects_new_spdx_and_matching_receipt_without_war_change(self):
        self.package()
        folder = self.inventory / 'migrated'
        spdx = folder / sbom.SPDX
        self.assertEqual(self.check()['migrated']['files'][sbom.SPDX]['sha256'], sha256(spdx))
        data = json.loads(spdx.read_bytes())
        data['packages'][1]['checksums'][0]['checksumValue'] = '0' * 64
        spdx.write_bytes(provenance.encode(data))
        receipt = folder / sbom.RECEIPT
        info = json.loads(receipt.read_bytes())
        info['files'][sbom.SPDX] = provenance.fingerprint(spdx.read_bytes())
        receipt.write_bytes(provenance.encode(info))
        with self.assertRaises(ValueError):
            self.check()

    def test_rejects_same_trial_bytes_resolved_under_another_group(self):
        self.package(group=Path('org/example'))
        with self.assertRaisesRegex(ValueError, '스타터와 SBOM'):
            self.check()

    def test_rejects_starter_from_another_phase(self):
        self.package()
        self.packages['baseline']['access'] = self.packages['migrated']['access']
        with self.assertRaisesRegex(ValueError, 'baseline/access'):
            self.check()

    def test_rejects_war_from_another_phase(self):
        self.package()
        self.runs[0]['war_sha256'] = self.runs[1]['war_sha256']
        with self.assertRaisesRegex(ValueError, 'WAR와 SBOM'):
            self.check()

    def test_receipt_alone_cannot_attest_database_handoff(self):
        (self.root / 'receipt.json').write_bytes(provenance.encode({'complete': True}))
        with self.assertRaisesRegex(ValueError, 'DB별 복귀 기록 누락'):
            statement.checked_persistence(self.work, self.root, self.runs)

    def test_rejects_other_boot_parent_despite_same_maven_coordinates(self):
        pom = self.root / 'pom.xml'
        pom.write_bytes(starters.parent_pom(run.PHASES['baseline']))
        installed = self.root / run.GROUP / 'transition/1/transition-1.pom'
        installed.parent.mkdir(parents=True)
        installed.write_bytes(starters.parent_pom(run.PHASES['migrated']))
        with self.assertRaisesRegex(ValueError, '저장소 POM'):
            statement.staged_pom(self.root, 'transition', pom)
