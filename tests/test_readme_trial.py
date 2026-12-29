import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import briefs, catalog, publication, readme_trial


class ReadmeTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patch = (catalog.ROOT / publication.PATCH).read_bytes()
        # 보관본 없이도 실제 패치의 전후 문맥을 Git에 전달한다.
        context = b''.join(line[1:] for line in cls.patch.splitlines(keepends=True) if line.startswith(b' '))
        cls.setup = (b'<repositories>\n<repository>\n<url>https://maven.egovframe.go.kr/maven/</url>\n'
                     b'</repository>\n</repositories>\n')
        cls.original = b'# Runtime\n' + b'\n' * 149 + context + cls.setup

    def archive(self, readme):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        repo = Path(temp.name) / 'saved objects.git'
        readme_trial.git('init', '--bare', '--quiet', '--template=', '--object-format=sha1', str(repo))

        def store(kind, content):
            return readme_trial.git('hash-object', '-w', '-t', kind, '--stdin', cwd=repo, data=content).strip()

        doc = store('blob', readme)
        pom = store('blob', b'<project/>\n')
        nested = readme_trial.git('mktree', cwd=repo, data=(
            b'100644 blob ' + doc + b'\tREADME.md\n'
            b'100755 blob ' + pom + b'\tpom.xml\n'
        )).strip()
        tree = readme_trial.git('mktree', cwd=repo, data=(
            b'040000 tree ' + nested + b'\tModule\n'
            b'100644 blob ' + doc + b'\tREADME.md\n'
        )).strip()
        return repo, tree.decode(), pom.decode()

    def candidate(self):
        repo, tree, _ = self.archive(self.original)
        folder = repo.parent / 'trial'
        git = readme_trial.git
        git('init', '--quiet', '--template=', '--object-format=sha1', '-b', readme_trial.TOPIC, str(folder))
        (folder / '.git/objects/info/alternates').write_text(f'{repo}/objects\n')

        def run(*args, data=None):
            return git(*args, cwd=folder, data=data)

        def snapshot(tree_id, *parents):
            # 합성 이력은 임시 저장소 안의 객체로만 만든다.
            header = f'tree {tree_id}\n' + ''.join(f'parent {p}\n' for p in parents)
            person = 'Test <test@example.invalid> 1234567890 +0000'
            raw = f'{header}author {person}\ncommitter {person}\n\nREADME\n'.encode()
            return run('hash-object', '-w', '-t', 'commit', '--stdin', data=raw).decode().strip()

        base = snapshot(tree)
        run('update-ref', 'refs/remotes/upstream/main', base)
        run('update-ref', 'HEAD', base)
        run('read-tree', '-mu', base)
        run('apply', '--index', '-', data=self.patch)
        result = readme_trial.expected_example(self.original, self.patch)
        patched = run('write-tree').decode().strip()

        def check(*, committed=False):
            return readme_trial.check_candidate(folder, result, committed=committed, base=base, tree=patched)

        return folder, run, snapshot, check, base, tree, patched

    def test_staged_candidate_rejects_dirty_worktree_mode_or_same_file_edit(self):
        folder, run, _, check, base, _, _ = self.candidate()
        index = folder / '.git/index'
        before = index.read_bytes()
        self.assertEqual(check(), base)
        self.assertEqual(index.read_bytes(), before)
        note = folder / 'private.txt'
        note.write_text('not part of the PR')
        with self.assertRaisesRegex(ValueError, '미추적'):
            check()
        note.unlink()
        run('update-index', '--chmod=+x', 'README.md')
        with self.assertRaisesRegex(ValueError, '인덱스'):
            check()
        run('update-index', '--chmod=-x', 'README.md')
        (folder / 'README.md').write_bytes(self.original + b'other change\n')
        with self.assertRaisesRegex(ValueError, '추가 변경'):
            check()
        run('add', 'README.md')
        with self.assertRaisesRegex(ValueError, '인덱스'):
            check()

    def test_candidate_requires_pinned_tracking_ref_base_and_branch(self):
        _, run, snapshot, check, base, tree, _ = self.candidate()
        moved = snapshot(tree, base)
        run('update-ref', 'refs/remotes/upstream/main', moved)
        with self.assertRaisesRegex(ValueError, 'upstream/main'):
            check()
        run('update-ref', 'refs/remotes/upstream/main', base)
        run('update-ref', 'HEAD', moved)
        with self.assertRaisesRegex(ValueError, 'HEAD'):
            check()
        run('symbolic-ref', 'HEAD', 'refs/heads/work')
        with self.assertRaisesRegex(ValueError, '브랜치'):
            check()

    def test_same_final_diff_does_not_excuse_extra_history_or_a_merge(self):
        folder, run, snapshot, check, base, tree, patched = self.candidate()
        other = snapshot(tree, base)
        for parents in ((other,), (base, other), ()):
            run('update-ref', 'HEAD', snapshot(patched, *parents))
            with self.subTest(parents=parents), self.assertRaisesRegex(ValueError, '단일 커밋'):
                check(committed=True)
        run('update-ref', 'HEAD', other)
        with self.assertRaisesRegex(ValueError, '전체 트리'):
            check(committed=True)
        tip = snapshot(patched, base)
        run('update-ref', 'HEAD', tip)
        self.assertEqual(check(committed=True), tip)
        (folder / 'Module/pom.xml').write_text('<project>changed</project>\n')
        run('add', 'Module/pom.xml')
        with self.assertRaisesRegex(ValueError, '추가 변경'):
            check(committed=True)

    def test_only_one_example_before_requirements_and_no_reapplication(self):
        repo, tree, _ = self.archive(self.original)
        preview, count, _ = readme_trial.apply_tree(repo, tree, self.patch)
        self.assertEqual(count, 3)
        self.assertEqual(preview, readme_trial.expected_example(self.original, self.patch))
        before, after = self.original.split('## 요구사항'.encode())
        self.assertTrue(preview.startswith(before + '**eGov 자체 빌드의 소스 JAR 찾기'.encode()))
        self.assertTrue(preview.endswith('## 요구사항'.encode() + after))
        self.assertEqual(preview.count(b'spring-webmvc-6.2.19-egov.2-sources.jar'), 1)
        self.assertEqual(preview.count(self.setup), 1)
        with self.assertRaisesRegex(ValueError, '이미'):
            readme_trial.check_base(readme_trial.MAIN, preview)

    def test_remote_requires_exact_branch_and_tag_snapshot_even_for_same_tree(self):
        main = readme_trial.MAIN
        beta = readme_trial.BETA_COMMIT
        refs = (f'ref: refs/heads/main\tHEAD\n{main}\tHEAD\n'
                f'{beta}\trefs/heads/5.1.x\n{main}\trefs/heads/main\n'
                f'{beta}\trefs/tags/{readme_trial.BETA}\n')
        readme_trial.check_remote(refs)
        for changed in (
            refs.replace('ref: refs/heads/main', 'ref: refs/heads/5.1.x'),
            refs.replace(main, beta),
            refs.replace(beta, main),
            refs + f'{main}\trefs/heads/contribution\n',
            refs.split(f'{beta}\trefs/tags/')[0],
            refs + f'{main}\trefs/tags/{readme_trial.BETA}^{{}}\n',
            refs + f'{main}\tHEAD\n',
        ):
            with self.subTest(refs=changed), self.assertRaisesRegex(ValueError, '원격 참조'):
                readme_trial.check_remote(changed)

    def test_shifted_context_must_not_be_accepted_even_when_git_can_apply(self):
        shifted = b'New intro\n' + self.original
        repo, tree, _ = self.archive(shifted)
        result, _, _ = readme_trial.apply_tree(repo, tree, self.patch)
        self.assertEqual(result, b'New intro\n' + readme_trial.expected_example(self.original, self.patch))
        with self.assertRaisesRegex(ValueError, '문맥'):
            readme_trial.expected_example(shifted, self.patch)

    def test_root_links_must_select_the_import_and_matching_property_not_adjacent_lines(self):
        prop = f'<spring.framework.version>{briefs.VERSION}</spring.framework.version>'
        dep = ('<dependency>\n<groupId>org.springframework</groupId>\n<artifactId>spring-framework-bom</artifactId>\n'
               '<version>${spring.framework.version}</version>\n<type>pom</type>\n<scope>import</scope>\n</dependency>')
        pom = ('\n' * 72 + prop + '\n' * 435 + dep).encode()
        readme_trial.check_anchors(pom)
        for changed in (b'\n' + pom, pom.replace(b'import', b'compile'), pom.replace(b'-egov.2', b''),
                        pom.replace(b'spring-framework-bom', b'spring-security-bom')):
            with self.subTest(changed=changed[-240:]), self.assertRaisesRegex(ValueError, '루트 POM'):
                readme_trial.check_anchors(changed)

    def test_open_pulls_must_not_hide_a_new_head_duplicate_or_another_page(self):
        rows = [dict(number=n, headSha=head, state='REPO_PULL_REQUEST_STATE_OPEN',
                     repoNameWithOwner='eGovFramework/egovframe-runtime')
                for n, (head, _) in readme_trial.PULLS.items()]

        def page(entries, **changes):
            dashboard = dict(results=entries, currentPage=1, totalPages=1,
                             totalCount=len(entries), openCount=len(entries))
            data = json.dumps({'payload': {'repoPullsDashboardContentRoute': dashboard | changes}})
            return f'<script type="application/json" data-target="react-app.embeddedData">{data}</script>'.encode()

        readme_trial.check_open_pulls(page(rows[::-1]))
        for changed in (page(rows, totalPages=2), page(rows, openCount=len(rows) + 1),
                        page(rows + [rows[0]]), page(rows[1:]),
                        page([dict(rows[0], headSha='a' * 40), *rows[1:]]),
                        page([dict(rows[0], number=99999), *rows[1:]]), b'<html></html>'):
            with self.subTest(page=changed[:160]), self.assertRaisesRegex(ValueError, 'PR'):
                readme_trial.check_open_pulls(changed)

    def test_maven_link_rejects_http_success_with_non_artifact_body(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256.*spring-framework-bom'):
            readme_trial.check_artifacts(lambda _: b'<html>unavailable</html>')

    def test_rendered_links_must_be_clickable_in_the_right_step_without_changing_surroundings(self):
        before = '<blockquote>Spring Boot</blockquote><h2>요구사항</h2><p>JDK 17</p>'
        root, version, bom, module, sources = briefs.EXAMPLE
        section = (
            '<p><strong>소스 JAR 찾기: <code>spring-webmvc</code> 예시</strong></p>'
            f'<ol><li><a href="{root}">루트 POM</a><a href="{version}">Spring Framework BOM 버전</a>'
            f'<a href="{bom}">해당 BOM</a></li><li><a href="{module}">모듈 POM</a>'
            f'<a href="{sources}">소스 JAR</a></li></ol>'
            '<p>소스 JAR만으로는 어떤 수정 커밋이 반영됐는지 확정할 수 없습니다.</p>'
        )
        after = before.replace('<h2>', section + '<h2>')
        readme_trial.check_rendered(before, after)
        for changed in (
            after.replace('#L508-L514', ''),
            after.replace(f'<a href="{sources}">소스 JAR</a>', f'<code>[소스 JAR]({sources})</code>'),
            after.replace('</li><li>', '').replace('버전</a>', '버전</a></li><li>'),
            after.replace('<ol>', '<ul>').replace('</ol>', '</ul>'),
            after.replace('Spring Boot', 'Boot'),
            after.replace('JDK 17', 'JDK 8'),
        ):
            with self.subTest(html=changed), self.assertRaisesRegex(ValueError, '렌더링'):
                readme_trial.check_rendered(before, changed)

    def test_stale_commit_and_changed_source_are_distinct(self):
        with self.assertRaisesRegex(ValueError, '커밋'):
            readme_trial.check_base('0' * 40, self.original)
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            readme_trial.check_base(readme_trial.MAIN, self.original)

    def test_unrelated_file_and_second_patch_rejected(self):
        other = self.patch.replace(b'README.md', b'pom.xml')
        for patch in (other, self.patch + other):
            with self.subTest(size=len(patch)), self.assertRaisesRegex(ValueError, '루트 README'):
                readme_trial.expected_example(self.original, patch)

    def test_pr_fields_keep_markdown_without_copying_private_section_labels(self):
        raw = (catalog.ROOT / publication.PR).read_bytes()
        fields = readme_trial.pr_fields(raw)
        self.assertNotIn('\n', fields['title'])
        self.assertTrue(fields['body'].startswith('## 수정 사유'))
        self.assertIn(f'({briefs.RUNTIME}/issues/503)', fields['body'])
        self.assertEqual(f"# PR 제목\n\n{fields['title']}\n\n# PR 본문\n\n{fields['body']}".encode(), raw)

    def test_public_link_policy_alone_cannot_detect_a_changed_pr_claim(self):
        original = (catalog.ROOT / publication.PR).read_bytes()
        for changed in (original + b'\nCloses #503\n', original.replace(b'\n', b'\r\n')):
            with self.subTest(size=len(changed)), self.assertRaisesRegex(ValueError, 'PR 문안.*SHA-256'):
                readme_trial.pr_fields(changed)

    def test_same_file_substituted_link_rejected(self):
        changed = self.patch.replace(b'-sources.jar', b'-tests.jar')
        with self.assertRaisesRegex(ValueError, '패치'):
            readme_trial.expected_example(self.original, changed)

    def test_missing_or_repeated_repository_configuration_rejected(self):
        for copies in (0, 2):
            source = self.original.replace(self.setup, self.setup * copies)
            with self.subTest(copies=copies), self.assertRaisesRegex(ValueError, 'Maven'):
                readme_trial.expected_example(source, self.patch)

    def test_collateral_change_or_mode_only_diff_rejected_by_tree_comparison(self):
        repo, tree, _ = self.archive(self.original)
        for extra in (self.patch.replace(b'README.md', b'Module/README.md'),
                      b'diff --git a/Module/pom.xml b/Module/pom.xml\nold mode 100755\nnew mode 100644\n'):
            with self.subTest(extra=extra[:40]), self.assertRaisesRegex(ValueError, '파일 모드'):
                readme_trial.apply_tree(repo, tree, self.patch + extra)

    def test_missing_unrelated_blob_is_not_a_verified_tree(self):
        repo, tree, pom = self.archive(self.original)
        (repo / 'objects' / pom[:2] / pom[2:]).unlink()
        with self.assertRaisesRegex(ValueError, '파일 객체'):
            readme_trial.apply_tree(repo, tree, self.patch)

    def test_patch_context_must_apply_even_with_requirements_heading(self):
        repo, tree, _ = self.archive(self.original.replace(b'Spring Boot', b'Boot'))
        with self.assertRaises(ValueError):
            readme_trial.apply_tree(repo, tree, self.patch)

    def test_new_objects_and_index_do_not_leak_into_archive(self):
        repo, tree, _ = self.archive(self.original)
        (repo / 'index').write_bytes(b'preserve this index')
        before = {p: p.read_bytes() for p in repo.rglob('*') if p.is_file()}
        readme_trial.apply_tree(repo, tree, self.patch)
        self.assertEqual(before, {p: p.read_bytes() for p in repo.rglob('*') if p.is_file()})
