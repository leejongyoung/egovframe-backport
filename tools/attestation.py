"""실행환경 모듈의 미서명 관측서 작성·대조와 별도 GitHub 출처 서명 검사."""

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from . import jar_compare, phase2, provenance, rebuild_report


STATEMENT = 'https://in-toto.io/Statement/v1'
SLSA = 'https://slsa.dev/provenance/v1'
WORKFLOW = '.github/workflows/build-provenance.yml'
REF = 'refs/heads/main'
BUILD_TYPE = 'https://actions.github.io/buildtypes/workflow/v1'
ISSUER = 'https://token.actions.githubusercontent.com'


def regular(path, label):
    if path.resolve() != path.absolute() or not path.is_file() or not path.stat().st_size:
        raise ValueError(f'{label}: 링크가 아닌 비어 있지 않은 일반 파일 필요')
    return path


def statement(tree, module, tag, reference):
    """대상 경로와 기준을 관측서에서 읽지 않는다. 기준 커밋은 루트 POM에 한정한다."""
    root = phase2.checked_xml(regular(tree / 'pom.xml', '루트 POM'), reference['sha256'])
    if module not in {m.text.strip() for m in root.findall('modules/module', phase2.NS)}:
        raise ValueError('루트에서 선언한 모듈 경로 필요')
    directory = tree / module
    raw = regular(directory / 'pom.xml', '모듈 POM').read_bytes()
    gav, packaging = rebuild_report.coordinates(ET.fromstring(raw))
    if packaging != 'jar':
        raise ValueError('기본 JAR 모듈 필요')
    group, artifact, version = gav
    path = directory / 'target' / f'{artifact}-{version}.jar'
    jar = jar_compare.inventory(regular(path, '재빌드 JAR'))
    pom = provenance.fingerprint(raw)
    embedded = f'META-INF/maven/{group}/{artifact}/pom.xml'
    if jar.files['metadata'].get(embedded) != pom['sha256']:
        raise ValueError('모듈 POM과 JAR 내장 POM 불일치')
    jdk = jar.main.get('build-jdk-spec', b'')
    plugin = re.fullmatch(rb'Maven JAR Plugin (\d+\.\d+\.\d+)', jar.main.get('created-by', b''))
    if not plugin or not re.fullmatch(rb'\d+(?:\.\d+)*', jdk):
        raise ValueError('JAR 매니페스트의 JDK·플러그인 표기 미확인')
    return {
        '_type': STATEMENT,
        'subject': [{'name': path.relative_to(tree).as_posix(), 'digest': {'sha256': jar.summary['sha256']}}],
        'predicateType': 'urn:egovframe-backport:local-build-observation:v1',
        'predicate': {
            'status': 'UNSIGNED', 'release': 'HOLD', 'tag': tag,
            'reference_root_pom': reference, 'module_pom': pom, 'gav': ':'.join(gav),
            'jar_bytes': jar.summary['bytes'],
            'manifest': {'build_jdk_spec': jdk.decode('ascii'), 'maven_jar_plugin': plugin[1].decode('ascii')},
        },
    }


def save(root, path, tree, raw):
    target = path.resolve()
    if (target != path.absolute() or target.suffix != '.json' or target.is_relative_to(tree.resolve())
            or not target.is_relative_to(root / 'build')):
        raise ValueError('입력 트리 밖 build/ 아래에 링크가 아닌 새 .json 필요')
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
        stream.write(raw)


def check(path, expected):
    if regular(path, '관측서').read_bytes() != expected:
        raise ValueError('재계산한 미서명 관측서와 불일치')


def verified_subject(output, repo_id, digest, name):
    # gh가 실제 검증한 결과만 사용한다. 번들에서 직접 읽은 주장으로 대체하지 않는다.
    results = json.loads(output, object_pairs_hook=provenance.unique_object)
    if not isinstance(results, list) or len(results) != 1:
        raise ValueError('검증된 출처 서명 한 건 필요')
    result = results[0]['verificationResult']
    if result['signature']['certificate']['sourceRepositoryIdentifier'] != repo_id:
        raise ValueError('서명 인증서의 저장소 ID 불일치')
    times = result['verifiedTimestamps']
    if not isinstance(times, list) or not times or not all(t['timestamp'] for t in times):
        raise ValueError('검증된 시각 누락')
    signed = result['statement']
    if (signed['_type'] != STATEMENT or signed['predicateType'] != SLSA
            or signed['subject'] != [{'name': name, 'digest': {'sha256': digest}}]):
        raise ValueError('서명 대상이 이 관측서 한 건이 아님')
    return result


def check_workflow(result, args, workflow):
    """인증서의 빌드 실행과 워크플로가 작성한 SLSA 주장을 각각 외부 기준에 묶는다."""
    repo = f'https://github.com/{args.repo}'
    signer = f'{repo}/{workflow}@{REF}'
    run = f'{repo}/actions/runs/{args.run_id}/attempts/{args.attempt}'
    cert = result['signature']['certificate']
    if (cert['buildTrigger'] != 'workflow_dispatch' or cert['runnerEnvironment'] != 'github-hosted'
            or cert['buildConfigURI'] != signer or cert['buildConfigDigest'] != args.commit
            or cert['runInvocationURI'] != run):
        raise ValueError('인증서의 워크플로·실행 기준 불일치')
    predicate = result['statement']['predicate']
    build = predicate['buildDefinition']
    github = build['internalParameters']['github']
    details = predicate['runDetails']
    if (build['buildType'] != BUILD_TYPE
            or build['externalParameters'] != {'workflow': {'repository': repo, 'path': workflow, 'ref': REF}}
            or github['repository_id'] != args.repo_id or github['event_name'] != cert['buildTrigger']
            or github['runner_environment'] != cert['runnerEnvironment']
            or build['resolvedDependencies'] != [{'uri': f'git+{repo}@{REF}', 'digest': {'gitCommit': args.commit}}]
            or details['builder']['id'] != signer or details['metadata']['invocationId'] != run):
        raise ValueError('SLSA 워크플로·커밋·실행 주장 불일치')
    return run


def gh_attestation(statement_path, bundle, root, *policy):
    command = [
        'gh', 'attestation', 'verify', statement_path.absolute(), '--hostname', 'github.com',
        '--bundle', bundle.absolute(), '--custom-trusted-root', root.absolute(),
        '--predicate-type', SLSA, '--format', 'json', *policy,
    ]
    # --bundle은 로그인 없이 사용할 수 있다. 호스트의 토큰·gh 설정을 넘기지 않는다.
    with tempfile.TemporaryDirectory() as home:
        env = {key: os.environ[key] for key in ('PATH', 'SYSTEMROOT') if key in os.environ}
        env.update(HOME=home, GH_CONFIG_DIR=home, GH_NO_UPDATE_NOTIFIER='1', GH_PROMPT_DISABLED='1')
        result = subprocess.run(command, cwd=home, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30)
    if result.returncode:
        raise ValueError('gh attestation verify 실패: 도구·번들·신뢰 루트·서명 정책 확인 필요')
    return result.stdout


def verify(args, digest):
    if not args.bundle:
        raise ValueError('서명 번들 누락: UNSIGNED')
    bundle = regular(args.bundle, '서명 번들')
    # gh는 일부만 검증된 여러 건에서도 성공할 수 있다. 단일 번들만 받는다.
    doc = json.loads(bundle.read_bytes(), object_pairs_hook=provenance.unique_object)
    if not isinstance(doc, dict) or 'dsseEnvelope' not in doc:
        raise ValueError('서명 번들 한 건 필요')
    if not args.trusted_root:
        raise ValueError('독립적으로 고정한 신뢰 루트 필요')
    root = regular(args.trusted_root, '신뢰 루트')
    raw = root.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.root_sha256:
        raise ValueError('독립적으로 고정한 신뢰 루트 SHA-256 불일치')
    if not raw.endswith(b'\n') or raw.count(b'\n') != 1:
        raise ValueError('신뢰 루트 JSONL 한 줄 필요')
    if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+', args.repo or '')
            or not re.fullmatch('[0-9a-f]{40}', args.commit or '')
            or not all(re.fullmatch('[1-9][0-9]*', n or '') for n in (args.repo_id, args.run_id, args.attempt))):
        raise ValueError('검증 기준 저장소·ID·커밋·실행 번호·시도 번호 필요')
    output = gh_attestation(
        args.statement, bundle, root, '--no-public-good',
        '--repo', args.repo, '--cert-identity', f'https://github.com/{args.repo}/{WORKFLOW}@{REF}',
        '--cert-oidc-issuer', ISSUER, '--deny-self-hosted-runners',
        '--source-ref', REF, '--source-digest', args.commit, '--signer-digest', args.commit,
    )
    result = verified_subject(output, args.repo_id, digest, args.statement.name)
    if result['signature']['certificate']['sourceRepositoryVisibilityAtSigning'] != 'private':
        raise ValueError('비공개 저장소의 서명 필요')
    return check_workflow(result, args, WORKFLOW)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('create', 'check', 'verify'):
        cmd = commands.add_parser(action, allow_abbrev=False)
        cmd.add_argument('--tree', type=Path, required=True)
        cmd.add_argument('--line', choices=phase2.CURRENT, required=True)
        cmd.add_argument('--module', required=True, help='루트 POM에 적힌 모듈 경로')
        cmd.add_argument('--statement', type=Path, required=True)
        if action == 'verify':
            policy = cmd.add_argument_group('서명 검증 기준 (누락 시 대조 후 실패)')
            for flag in ('bundle', 'trusted-root', 'root-sha256', 'repo', 'repo-id', 'commit', 'run-id', 'attempt'):
                policy.add_argument('--' + flag, type=Path if flag in ('bundle', 'trusted-root') else str)
    args = parser.parse_args(argv)
    try:
        lock, _, _ = provenance.check(phase2.ROOT)
        tag = phase2.CURRENT[args.line]
        raw = provenance.encode(statement(args.tree, args.module, tag, lock['releases'][tag]))
        digest = hashlib.sha256(raw).hexdigest()
        if args.action == 'create':
            save(phase2.ROOT, args.statement, args.tree, raw)
        else:
            check(args.statement, raw)
        status = 'UNSIGNED · 서명 미검증'
        if args.action == 'verify':
            run = verify(args, digest)
            status = f'관측서의 GitHub 출처 서명 확인 · {run}'
        print(f'{tag} · 관측서 SHA-256 {digest} · {status} · HOLD')
    except (OSError, ValueError, TypeError, KeyError, csv.Error, ET.ParseError, BadZipFile, zlib.error,
            EOFError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f'출처 검사 실패 · HOLD: {exc}\n')


if __name__ == '__main__':
    main()
