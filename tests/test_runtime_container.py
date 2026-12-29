import tempfile
import unittest
from pathlib import Path

from tools import validation_inputs
from verification.runtime.container import run


class RuntimeContainerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.source, self.repository = root / 'source', root / 'cache'
        self.source.mkdir()
        self.repository.mkdir()

    def test_symlink_cannot_hide_nested_cache(self):
        nested = self.source / 'local'
        nested.mkdir()
        alias = self.repository / 'alias'
        alias.symlink_to(nested, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, '독립'):
            run.inputs(self.source, alias)

    def test_worktree_pointer_and_user_settings_stay_out_of_mounts(self):
        for path in (self.source / '.git', self.repository / 'settings.xml'):
            with self.subTest(path=path.name):
                path.touch()
                with self.assertRaisesRegex(ValueError, '제외 필요'):
                    run.inputs(self.source, self.repository)
                path.unlink()

    def test_mount_options_cannot_be_embedded_in_a_path(self):
        path = self.source.with_name('source,readonly=false')
        path.mkdir()
        with self.assertRaisesRegex(ValueError, '마운트 경로'):
            run.inputs(path, self.repository)

    def test_modified_root_rejected_before_dependency_selection(self):
        (self.source / 'pom.xml').write_text('<project><version>4.3.2</version></project>')
        with self.assertRaisesRegex(ValueError, 'POM SHA-256'):
            run.check_inputs('line43', 'line43', self.source, self.repository)

    def test_control_only_applies_to_43(self):
        with self.assertRaisesRegex(ValueError, 'line43'):
            run.target('line51', True)

    def test_remote_tracking_does_not_replace_binary_verification(self):
        jar = self.repository / validation_inputs.BINARY
        jar.parent.mkdir(parents=True)
        jar.write_bytes(b'not the distribution')
        marker = jar.parent / '_remote.repositories'
        marker.write_text(f'{jar.name}>egovframe=\n{jar.with_suffix(".pom").name}>egovframe=\n')
        with self.assertRaisesRegex(ValueError, '배포본 불일치'):
            run.check_control(self.repository)
