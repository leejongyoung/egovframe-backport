"""PR 시험 병합본에서 일반 문서만 바뀌었음을 확인할 수 있을 때만 Java 검증을 생략한다."""

import os
import re
import subprocess


# 하위 디렉터리를 자동으로 허용하지 않는다. 특히 src 안의 Markdown은 시험 입력일 수 있다.
DOC_DIRS = frozenset(b'''
    advisories artifacts compatibility contribution history reports reviews sbom upstream verification
    verification/database verification/database/mariadb verification/database/postgresql
    verification/gradle verification/maven verification/sample verification/tomcat
    verification/runtime verification/runtime/ai-integrations verification/runtime/beta-services
    verification/runtime/container verification/runtime/controls verification/runtime/controls/batch-close
    verification/runtime/controls/premain verification/runtime/fieldchecks verification/runtime/jpa-batch
    verification/runtime/native verification/runtime/recovery verification/runtime/services
    verification/runtime/validation verification/runtime/validation/ant verification/runtime/windows
    verification/services verification/services/boot verification/services/cassandra
    verification/services/mongodb verification/services/r2dbc verification/services/redis
    verification/transition verification/transition/access verification/transition/portal
    verification/transition/starters verification/transition/starters/logging
    verification/transition/starters/security verification/transition/war
    verification/web-sample verification/web-sample/screens
'''.split())


def documentation(path):
    if path in (b'README.md', b'CONTRIBUTING.md', b'.github/pull_request_template.md'):
        return True
    folder, _, name = path.rpartition(b'/')
    return folder in DOC_DIRS and re.fullmatch(rb'[A-Za-z0-9][A-Za-z0-9._-]*\.md', name) is not None


def docs_only(raw, count):
    # git diff --raw -z --no-renames: 메타데이터와 경로의 쌍. 이름 변경은 삭제와 추가로 검사한다.
    fields = raw.split(b'\0')
    if not raw or fields[-1] or len(fields) % 2 != 1 or str(len(fields) // 2) != count:
        return False
    for index in range(0, len(fields) - 1, 2):
        if not re.fullmatch(rb':(?:000000 100644|100644 (?:100644|000000)) [a-f0-9]{40} [a-f0-9]{40} [AMD]',
                            fields[index]) or not documentation(fields[index + 1]):
            return False
    return True


def scope(env):
    if env.get('GITHUB_EVENT_NAME') != 'pull_request':
        return 'full'
    merge, base, head = (env.get(key, '') for key in ('GITHUB_SHA', 'BASE_SHA', 'HEAD_SHA'))
    count = env.get('CHANGED_FILES', '')
    if not count or not all(re.fullmatch('[a-f0-9]{40}', sha) for sha in (merge, base, head)):
        return 'full'
    try:
        parents = subprocess.check_output(['git', 'rev-list', '--parents', '-1', merge])
        if parents.split() != [sha.encode() for sha in (merge, base, head)]:
            return 'full'
        raw = subprocess.check_output(['git', 'diff', '--raw', '-z', '--no-abbrev', '--no-renames',
                                       '--no-ext-diff', '--ignore-submodules=none', base, merge, '--'])
    except (OSError, subprocess.CalledProcessError):
        return 'full'
    return 'docs' if docs_only(raw, count) else 'full'


if __name__ == '__main__':
    print(scope(os.environ))
