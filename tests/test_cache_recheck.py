import shutil
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from tools import cache, classpath_parity, run_matrix


class RetainedCacheTest(unittest.TestCase):
    def setUp(self):
        scratch = run_matrix.ROOT / 'build/phase15/63'
        scratch.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'run'
        self.folder = self.root / 'cache'
        self.inventory = self.root / 'inventory.csv'
        self.selected = run_matrix.Cache.select(self.folder)
        modules = self.selected.gradle / 'caches/modules-2'
        metadata = modules / 'metadata-2.1/module-metadata.bin'
        metadata.parent.mkdir(parents=True)
        metadata.write_bytes(b'metadata')
        for run in classpath_parity.plan():
            group, name, version = run.servlet_api.split(':')
            jar = f'{name}-{version}.jar'
            path = self.source / run.directory / classpath_parity.CLASSPATH
            path.parent.mkdir(parents=True)
            if run.scope == 'baseline':
                artifact = self.selected.repository.joinpath(*group.split('.'), name, version, jar)
            else:
                artifact = modules / 'files-2.1' / group / name / version / 'abc' / jar
                self.gradle_input = path
                self.gradle_jar = artifact
            if not artifact.exists():
                artifact.parent.mkdir(parents=True)
                with ZipFile(artifact, 'x') as archive:
                    archive.writestr(ZipInfo('Api.class'), run.line)
            path.write_text(str(artifact), encoding='utf-8')

    def test_identical_jar_in_other_gradle_root_is_not_granted(self):
        self.selected.record(self.inventory)
        other = self.root / 'other' / self.gradle_jar.relative_to(self.folder)
        other.parent.mkdir(parents=True)
        shutil.copyfile(self.gradle_jar, other)
        self.gradle_input.write_text(str(other), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Gradle 캐시 밖'):
            cache.recheck(self.source, self.inventory, self.folder)

    def test_linked_cache_root_is_not_resolved_away(self):
        self.selected.record(self.inventory)
        alias = self.root / 'alias'
        alias.symlink_to(self.folder, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, '링크'):
            cache.recheck(self.source, self.inventory, alias)

    def test_valid_inventory_cannot_mask_different_common_jar(self):
        with ZipFile(self.gradle_jar, 'a') as archive:
            archive.writestr(ZipInfo('Other.class'), 'different')
        self.selected.record(self.inventory)
        with self.assertRaisesRegex(ValueError, 'Maven·Gradle 좌표·SHA-256 불일치'):
            cache.recheck(self.source, self.inventory, self.folder)

    def test_changed_cache_is_not_repaired_or_rerecorded(self):
        self.selected.record(self.inventory)
        original = self.inventory.read_bytes()
        self.gradle_jar.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, '캐시 크기 또는 SHA-256 불일치'):
            cache.recheck(self.source, self.inventory, self.folder)
        self.assertEqual(self.inventory.read_bytes(), original)
        self.assertEqual(self.gradle_jar.read_bytes(), b'changed')
