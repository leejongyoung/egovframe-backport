"""보관된 Maven 로그와 기본 JAR을 묶어 같은 계열·좌표끼리 비교한다."""

import argparse
import re
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from . import cache, jar_compare, phase2, rebuild_report


@dataclass(frozen=True)
class Build:
    tree: str
    line: str
    jdk: str
    maven: str
    plugin: str
    excluded: str = ''
    log: str = ''


MVC = 'org.egovframe.rte.ptl.mvc'
VALIDATION = 'spring-modules-validation'
BUILDS = (
    Build('source43', '4.3.2', '1.8', '3.9.16', '3.5.0', MVC),
    Build('control43', '4.3.2', '1.8', '3.9.16', '3.5.0', VALIDATION),
    Build('javac17-43', '4.3.2', '17', '3.9.16', '3.5.0', VALIDATION, 'maven3916-jdk17'),
    Build('jdk17-43', '4.3.2', '17', '3.9.12', '3.4.1', VALIDATION),
    Build('source51', '5.1.0-Beta-2', '17', '3.9.16', '3.5.0'),
    Build('jdk17-51', '5.1.0-Beta-2', '17', '3.9.12', '3.4.1'),
)


def check_log(build, text, targets):
    status = 'FAILURE' if build.excluded == MVC else 'SUCCESS'
    if re.findall(r'^\[INFO\] BUILD (\w+)$', text, re.M) != [status]:
        raise ValueError(f'{build.tree}: 빌드 결과 불일치')
    if status == 'FAILURE' and not re.search(r'^\[INFO\] ' + re.escape(MVC) + r' .* FAILURE \[', text, re.M):
        raise ValueError('원본 MVC 실패 기록 누락')
    plugins = re.findall(r'^\[INFO\] --- jar:([\d.]+):jar \(default-jar\) @ (\S+) ---$', text, re.M)
    if Counter(plugins) != Counter((build.plugin, gav[1]) for gav in targets):
        raise ValueError(f'{build.tree}: JAR 플러그인 실행 목록 불일치')
    paths = re.findall(r'^\[INFO\] Building jar: (.+\.jar)$', text, re.M)
    binaries = Counter(Path(path.rpartition(f'/{build.tree}/')[2]) for path in paths
                       if not path.endswith(('-sources.jar', '-javadoc.jar')))
    if binaries != Counter(path.relative_to(build.tree) for path in targets.values()):
        raise ValueError(f'{build.tree}: 기본 JAR 생성 경로 불일치')


def targets_for(base, build, digest):
    # 여기서는 모듈 선언과 target만 읽고 센터 파일은 계열별로 한 번씩 따로 검사한다.
    rows = rebuild_report.reactor(base / build.tree, digest, base / 'center', {}, False)
    targets = {}
    poms = {}
    for row in rows:
        if not row.gav:
            raise ValueError(f'{build.tree}/{row.path}: 모듈 POM 누락')
        gav = tuple(row.gav.split(':'))
        poms[gav] = row.pom_sha256
        if row.packaging != 'jar':
            continue
        if gav[1] == build.excluded:
            if row.target:
                raise ValueError(f'{build.tree}: 제외 모듈의 target 잔존: {gav[1]}')
            continue
        if not row.target:
            raise ValueError(f'{build.tree}: 기본 JAR 누락: {gav[1]}')
        targets[gav] = Path(build.tree, row.path, row.target['path'])
    log = base / f'{build.log or build.tree}.log'
    check_log(build, log.read_text(encoding='utf-8'), targets)
    return targets, poms


def load(base):
    tags = phase2.releases(phase2.ROOT / 'artifacts/releases.csv')
    pins = {pin.gav: pin for pin in cache.runtime_pins(phase2.ROOT) if pin.suffix == '.jar'}
    poms = {}
    center = {}
    runs = {}
    seen = set()
    for build in BUILDS:
        targets, declared = targets_for(base, build, tags[phase2.CURRENT[build.line]])
        if poms.setdefault(build.line, declared) != declared:
            raise ValueError(f'{build.tree}: 모듈 좌표 또는 POM 해시 불일치')
        run = runs[build.tree] = {}
        for gav, path in targets.items():
            if gav not in center:
                _, original = rebuild_report.reference(base / 'center', pins.get(gav))
                if original is None:
                    raise ValueError(f'{gav[1]}: 센터 원장 또는 캐시 누락')
                center[gav] = jar_compare.inventory(original)
                if center[gav].summary['sha256'] != pins[gav].sha256:
                    raise ValueError(f'{gav[1]}: 비교 중 센터 JAR 변경')
                stat = original.stat()
                seen.add((stat.st_dev, stat.st_ino))
            target = base / path
            stat = target.stat()
            identity = stat.st_dev, stat.st_ino
            if identity in seen:
                raise ValueError(f'{path}: 동일 파일 재사용')
            seen.add(identity)
            jar = run[gav] = jar_compare.inventory(target)
            if (jar.main.get('build-jdk-spec') != build.jdk.encode() or
                    jar.main.get('created-by') != f'Maven JAR Plugin {build.plugin}'.encode()):
                raise ValueError(f'{path}: 매니페스트와 실행 조건 불일치')
    return center, runs


def compare(left, right):
    counts = Counter()
    fields = Counter()
    for gav, b in right.items():
        a = left[gav]
        ac, bc = a.files['classes'], b.files['classes']
        counts['jar'] += 1
        counts['empty'] += not ac and not bc
        counts['modules'] += bool(ac) and ac == bc
        counts['removed'] += len(ac.keys() - bc.keys())
        counts['added'] += len(bc.keys() - ac.keys())
        for path in ac.keys() & bc.keys():
            counts['equal' if ac[path] == bc[path] else 'changed'] += 1
        counts['whole'] += a.summary['sha256'] == b.summary['sha256']
        if a.manifest_sha256 is None or b.manifest_sha256 is None:
            raise ValueError(f'{gav[1]}: 매니페스트 누락')
        counts['manifest'] += a.manifest_sha256 == b.manifest_sha256
        fields.update(k for k in a.main.keys() | b.main.keys() if a.main.get(k) != b.main.get(k))
    return counts, fields


def row(label, left, right):
    c, fields = compare(left, right)
    changes = ', '.join(f'`{key}` {value}' for key, value in sorted(fields.items())) or '없음'
    return (f"| {label} | {c['jar']} | {c['modules']}/{c['jar'] - c['empty']} | {c['equal']} | "
            f"{c['changed']} | {c['removed']}/{c['added']} | {c['manifest']} | {c['whole']} | {changes} |")


def report(base):
    center, runs = load(base)
    lines = ['# Maven·JDK 조합별 기본 JAR 비교', '',
             '2026-12-29 KST · [4.3.2](../verification/runtime/line43.md)와 '
             '[5.1.0 Beta-2](../verification/runtime/line51.md)의 기존 산출물만 읽었다. '
             '새 빌드나 시험 실행이 아니다.', '',
             '| 작업 트리 | 계열 | 비교에서 빠진 모듈 | Build-Jdk-Spec | Maven | JAR 플러그인 | 로그 |',
             '| --- | --- | --- | --- | --- | --- | --- |']
    for b in BUILDS:
        excluded = {MVC: 'MVC 실패', VALIDATION: 'validation 제외', '': '없음'}[b.excluded]
        lines.append(f'| `{b.tree}` | {b.line} | {excluded} | {b.jdk} | {b.maven} | {b.plugin} | '
                     f'`{b.log or b.tree}.log` |')
    lines += ['', 'Maven 본체 버전은 [실행 기록](jar-comparison.md)의 조건이다. 로그의 JAR 플러그인 버전과 '
              '생성 경로, 매니페스트의 `Created-By`·`Build-Jdk-Spec`을 대조했다. '
              '`javac17-43.log`는 webservice 의존성 해석에 실패한 앞선 실행이므로 합산하지 않았다.', '',
              '## 같은 좌표의 차이', '',
              '위 여섯 행의 기준은 센터이고 아래 세 행은 빌드끼리 직접 비교한다. 클래스 모듈은 양쪽 모두 클래스가 없는 '
              'JPA·MongoDB를 분모에서 뺀 경로·바이트 일치 수다. 클래스 파일은 같은 경로의 일치·변경과 '
              '한쪽에만 있는 경로를 구분했다. 매니페스트와 전체 JAR은 각각 SHA-256 일치 수이며, '
              '주 속성별 차이는 추가·삭제도 포함한다.', '',
              '| 기준 → 대상 | JAR 쌍 | 클래스 모듈 | 파일 일치 | 파일 변경 | 기준만/대상만 | 매니페스트 | 전체 JAR | 주 속성 차이(쌍) |',
              '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
    for name, run in runs.items():
        lines.append(row(f'센터 → `{name}`', center, run))
    for left, right in (('control43', 'javac17-43'), ('javac17-43', 'jdk17-43'), ('source51', 'jdk17-51')):
        if runs[left].keys() != runs[right].keys():
            raise ValueError(f'{left}·{right}: 비교 좌표 불일치')
        lines.append(row(f'`{left}` → `{right}`', runs[left], runs[right]))
    lines += ['', '4.3 원본은 MVC 대신 로컬 validation이 들어간다. 센터 validation을 입력으로 쓴 세 대조군과 '
              'JAR 수가 같아도 같은 집합이 아니다. 4.3의 컴파일 대상은 Java 8, 5.1은 17이다. '
              'JDK 전환 때 의존성 해석도 달라질 수 있고, Maven 전환 때 기본 JAR 플러그인도 바뀌었다. '
              '컴파일러나 Maven 하나의 효과로 단정하거나 센터 도구 버전을 역산할 수 없다. '
              '[ZIP 시각·권한 차이](jar-comparison.md)와 전체 파일 일치는 별개다.', '',
              '## 다시 집계하기', '', '```sh', 'python3 -m tools.build_matrix --input build/phase7', '```', '',
              '위 트리와 로그, `center` 캐시가 필요하다. [루트 POM 해시](releases.csv)와 계열 내 모듈별 POM 해시, '
              '[센터 원장](build-inputs.json)의 크기·SHA-256을 검사한다. 로그와 파일 이름의 대응만으로 '
              '작업 트리 전체나 생성 이력이 증명되지는 않는다.', '']
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True, help='보관한 빌드 트리·로그·center 상위 경로')
    parser.add_argument('--output', type=Path, help='Markdown 파일 (기본: 표준 출력)')
    args = parser.parse_args(argv)
    try:
        text = report(args.input)
        if args.output:
            rebuild_report.save(args.output, text)
        else:
            print(text, end='')
    except (OSError, ValueError, ET.ParseError, BadZipFile, zlib.error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
