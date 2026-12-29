import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.runner_policy import CANDIDATE, ROOT, WORKFLOW, native_review, review, unique_keys


class NativePolicyTests(unittest.TestCase):
    sha = 'b' * 40

    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / 'request.json'
        self.plan = {
            'repository': 'leejongyoung/egovframe-backport', 'target': 'macos-ai', 'route': 'manual',
            'os': 'macos-15-intel', 'arch': 'x64', 'translated': False, 'line': 'line51',
            'source_commit': '617153f5854ed707b93a3783f2b95743035460b1', 'jdk': 17,
            'isolation': 'sandbox-exec', 'disposable': True, 'credentials': False, 'shared_cache': False,
            'operator': 'reviewer', 'reviewed_sha': self.sha, 'expires_utc': '2099-01-01T00:00:00Z',
        }

    def inspect(self, target='macos-ai', **changes):
        raw = json.dumps(self.plan | changes).encode()
        self.path.write_bytes(raw)
        return native_review(target, self.path, hashlib.sha256(raw).hexdigest(), self.sha, 'reviewer')

    def test_matching_plan_is_not_permission_or_os_evidence(self):
        result = self.inspect()
        self.assertEqual(result['status'], 'STATIC_MATCH_ONLY')
        self.assertEqual((result['execution'], result['release']), ('HOLD', 'HOLD'))
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.path.write_bytes(self.path.read_bytes() + b'\n')
        for approved in (None, digest):
            self.assertEqual(native_review('macos-ai', self.path, approved, self.sha, 'reviewer')['status'], 'HOLD')

    def test_even_pinned_request_cannot_expand_scope(self):
        for change in ({'arch': 'arm64'}, {'translated': True}, {'route': 'self-hosted'},
                       {'disposable': 1}, {'shared_cache': True}, {'credentials': True},
                       {'isolation': 'offline'}, {'jdk': 8}, {'source_commit': self.sha},
                       {'operator': 'other'}, {'reviewed_sha': 'a' * 40}, {'command': 'extra'},
                       {'expires_utc': '2000-01-01T00:00:00Z'}, {'expires_utc': None}):
            with self.subTest(change=change):
                self.assertEqual(self.inspect(**change)['status'], 'HOLD')
        self.assertEqual(self.inspect('macos-premain')['status'], 'HOLD')

    def test_batch_is_not_unc_or_hosted_approval(self):
        self.plan.update(target='windows-batch', os='windows-2025', isolation='offline')
        self.assertEqual(self.inspect('windows-batch')['status'], 'STATIC_MATCH_ONLY')
        self.plan.update(target='windows-unc')
        self.assertEqual(self.inspect('windows-unc')['status'], 'HOLD')
        self.assertEqual(self.inspect('windows-unc', isolation='offline-loopback-egov-batch')['status'],
                         'STATIC_MATCH_ONLY')
        for target in ('windows-sql', 'windows-vfs'):
            self.plan = native_review(target, sha=self.sha, operator='reviewer')['required']
            result = self.inspect(target, expires_utc='2099-01-01T00:00:00Z')
            self.assertEqual(result['status'], 'HOLD')
            self.assertIn('github-hosted', result['blocked_by'][0])


class RunnerPolicyTests(unittest.TestCase):
    sha = 'a' * 40
    url = 'https://api.github.com/orgs/leejongyoung/actions/runner-groups/23/repositories'
    selection = f'leejongyoung/egovframe-backport/.github/workflows/isolated-catalog.yml@{sha}'
    baseline = (ROOT / WORKFLOW).read_text(encoding='utf-8')
    proposal = """name: Isolated Catalog

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  validate:
    if: >-
      github.repository == 'leejongyoung/egovframe-backport' && github.event.repository.private &&
      !github.event.repository.fork && github.actor == 'reviewer' &&
      github.ref == 'refs/heads/main' && github.ref_protected && github.run_attempt == 1
    runs-on:
      group: egovframe-catalog-jit
      labels: [self-hosted, linux, x64, jit]
    timeout-minutes: 5
""" + baseline[baseline.index('    steps:\n'):baseline.index('      - uses: actions/upload-artifact@')]

    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.directory / CANDIDATE
        self.path.write_text(self.proposal, encoding='utf-8')
        self.group = {'id': 23, 'name': 'egovframe-catalog-jit', 'default': False, 'inherited': False,
                      'visibility': 'selected', 'allows_public_repositories': False, 'restricted_to_workflows': True,
                      'selected_workflows': [self.selection], 'selected_repositories_url': self.url}
        self.repo = {'full_name': 'leejongyoung/egovframe-backport', 'private': True, 'fork': False}
        self.page = {'total_count': 1, 'repositories': [self.repo]}

    def inspect(self, *, group=None, page=None, sha=sha, operator='reviewer'):
        access = {'group': self.group if group is None else group, self.url: self.page if page is None else page}
        return review(self.directory, access, sha, operator)['status']

    def test_separate_review_does_not_admit_existing_automatic_catalog(self):
        (self.directory / WORKFLOW.name).write_text(self.baseline, encoding='utf-8')
        self.assertEqual(self.inspect(), 'STATIC_MATCH_ONLY')
        self.assertEqual(review(self.directory)['status'], 'HOLD')
        self.path.unlink()
        self.assertEqual(self.inspect(), 'HOLD')
        inventory = review(self.directory)['workflows'][WORKFLOW.name]
        self.assertIn('pull_request', inventory['events'])
        self.assertIn('수동 전용 아님', inventory['blocked_by'])

    def test_approval_cannot_move_to_different_operator_commit_or_branch(self):
        self.assertEqual(self.inspect(operator='someone-else'), 'HOLD')
        self.assertEqual(self.inspect(sha='b' * 40), 'HOLD')
        for ref in ['main', 'refs/heads/main', 'a' * 12, '0' * 40]:
            selected = self.selection.replace(self.sha, ref)
            with self.subTest(ref=ref):
                self.assertEqual(self.inspect(group=dict(self.group, selected_workflows=[selected]), sha=ref), 'HOLD')

    def test_untrusted_route_or_step_never_inherits_group_approval(self):
        for before, after in (
                ('  workflow_dispatch:', '  workflow_dispatch:\n  pull_request_target:'),
                ('  workflow_dispatch:', '  workflow_dispatch:\n  push:'),
                ('github.ref_protected', 'true'), ('github.run_attempt == 1', 'true'),
                ('group: egovframe-catalog-jit', 'group: shared'), ('contents: read', 'contents: write'),
                ('persist-credentials: false', 'persist-credentials: true'),
                ('    steps:', '    env: {KEY: "${{ secrets.KEY }}"}\n    steps:'),
                ('    steps:', '    steps:\n      - uses: actions/cache@v4'),
                ('    steps:', '    steps:\n      - run: echo unexpected'),
                ('    steps:', '    runs-on: [self-hosted]\n    steps:'),
                ('    steps:', '    strategy: {matrix: {n: [1, 2]}}\n    steps:')):
            with self.subTest(after=after):
                self.path.write_text(self.proposal.replace(before, after), encoding='utf-8')
                self.assertEqual(self.inspect(), 'HOLD')

    def test_group_scope_and_hidden_second_page(self):
        for key, value in [('default', True), ('inherited', True), ('visibility', 'private'),
                           ('restricted_to_workflows', 1), ('allows_public_repositories', True),
                           ('selected_workflows', [self.selection, 'another.yml@main']), ('id', 24)]:
            with self.subTest(key=key):
                self.assertEqual(self.inspect(group={**self.group, key: value}), 'HOLD')
        self.assertEqual(self.inspect(page=dict(self.page, total_count=2)), 'HOLD')
        for change in [{'fork': True}, {'private': False}, {'full_name': 'other/egovframe-backport'}]:
            with self.subTest(change=change):
                self.assertEqual(self.inspect(page=dict(self.page, repositories=[self.repo | change])), 'HOLD')

    def test_ambiguous_group_and_linked_workflow_rejected(self):
        with self.assertRaisesRegex(ValueError, '중복'):
            json.loads('{"group":{"default":true,"default":false}}', object_pairs_hook=unique_keys)
        target = self.path.rename(self.directory / 'other.txt')
        self.path.symlink_to(target)
        with self.assertRaisesRegex(ValueError, '일반 파일'):
            self.inspect()
