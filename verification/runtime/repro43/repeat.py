"""4.3.2 Foundation 일부를 두 번 빌드해 센터·기존 JDK 8/17 결과와 비교한다."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import BadZipFile

from tools import cache, jar_delta

from .build import BUILD, COMMIT, OBJECTS, ROOT, build

TAG = 'v4.3.2-Final'
CENTER = BUILD / 'phase7/center'
BASES = {'original': BUILD / 'phase8/04/source43', 'matched': BUILD / 'phase7/jdk17-43'}
# 구버전 XSD를 포함한 세 모듈과 그 내부 의존성만 새로 컴파일한다.
MODULES = tuple('Foundation/org.egovframe.rte.fdl.' + name for name in
                ('logging', 'cmmn', 'property', 'string', 'access', 'crypto', 'security'))
RUN = r'''
stamp=$1
projects=$2
shift 2
for arm in a b; do
  umask 077
  mkdir "/tmp/$arm" "/out/$arm"
  cd "/tmp/$arm"
  tar -xf /source.tar --no-same-permissions
  umask 022
  /bin/sh "$maven" -B -o -ntp -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/cache \
    -pl "$projects" -Dproject.build.outputTimestamp="$stamp" compile \
    org.apache.maven.plugins:maven-jar-plugin:3.4.1:jar
  for module in "$@"; do
    cp "$module/target/${module##*/}-4.3.2.jar" "/out/$arm/"
  done
done
'''


def baselines(pins):
    groups = {}
    for label, tree in BASES.items():
        saved = json.loads((BUILD / f'phase8/12/{label}.json').read_text())
        line, = (row for row in saved['lines'] if row['tag'] == TAG)
        pairs = {}
        for module, pin in pins.items():
            gav = ':'.join(pin.gav)
            row, = (r for r in line['modules'] if r['path'] == module and r['gav'] == gav)
            path = Path('target') / pin.relative.name
            pair = jar_delta.compare(CENTER / pin.relative, tree / module / path)
            if (pair['official']['bytes'], pair['official']['sha256']) != (pin.size, pin.sha256):
                raise ValueError(f'{gav}: 센터 원장 불일치')
            if row['target'] != {'path': path.as_posix(), 'bytes': pair['rebuilt']['bytes'],
                                 'sha256': pair['rebuilt']['sha256']}:
                raise ValueError(f'{gav}: {label} JAR 기록 불일치')
            pairs[gav] = pair
        groups[label] = pairs
    return groups


def summary(pairs):
    result = jar_delta.summarize(pairs.values())
    result['classes_changed'] = sum(len(p['differences']['classes']['changed']) for p in pairs.values())
    result['common_entries'] = sum(p['zip']['common_entries'] for p in pairs.values())
    for field in ('manifest_equal', 'bytecode_match', 'identical'):
        result[field] = sum(p[field] for p in pairs.values())
    for field in ('central_order_changed', 'local_order_changed'):
        result[field] = sum(p['zip'][field] for p in pairs.values())
    return result


def measure():
    pins = cache.runtime_pins(ROOT)
    selected = {}
    for module in MODULES:
        pin, = (p for p in pins if p.suffix == '.jar' and
                tuple(p.gav) == ('org.egovframe.rte', Path(module).name, '4.3.2'))
        selected[module] = pin
    groups = baselines(selected)
    # 센터의 ZIP 시각이 아닌 소스 커밋 시각을 모든 모듈에 공통으로 쓴다.
    stamp = subprocess.check_output(['git', '-C', OBJECTS, 'show', '-s', '--format=%ct', COMMIT],
                                    text=True).strip()
    root = BUILD / 'phase12/35'
    root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=root, prefix='repeat-'))
    print(work.relative_to(ROOT), flush=True)
    paths = ['*/*/pom.xml', *(m + '/src/main' for m in MODULES)]
    image = build(work, paths, RUN, [stamp, ','.join(MODULES), *MODULES])
    fixed, preserved, repeated = {}, {}, {}
    for module, pin in selected.items():
        gav = ':'.join(pin.gav)
        a, b = (work / 'jars' / arm / pin.relative.name for arm in ('a', 'b'))
        fixed[gav] = jar_delta.compare(CENTER / pin.relative, a)
        preserved[gav] = jar_delta.compare(BASES['matched'] / module / 'target' / pin.relative.name, a)
        repeated[gav] = jar_delta.compare(a, b)
        if (fixed[gav]['official'] != groups['matched'][gav]['official'] or
                preserved[gav]['official'] != groups['matched'][gav]['rebuilt'] or
                fixed[gav]['rebuilt'] != preserved[gav]['rebuilt'] or
                fixed[gav]['rebuilt'] != repeated[gav]['official']):
            raise ValueError(f'{gav}: 대조 중 입력 변경')
    groups.update(fixed=fixed, matched_vs_fixed=preserved, repeat=repeated)
    totals = {name: summary(pairs) for name, pairs in groups.items()}
    same_content = all(p['classification'] != 'content' and not p['zip']['official_only_dirs'] and
                       not p['zip']['rebuilt_only_dirs'] for p in preserved.values())
    same_bytes = all(p['identical'] for p in repeated.values())
    report = dict(commit=COMMIT, image=image, output_timestamp=int(stamp), summary=totals,
                  content_preserved=same_content, repeat_identical=same_bytes, modules=groups)
    with (work / 'results.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write('\n')
    for name, total in totals.items():
        print(f"{name}: 전체 일치 {total['identical']}/{total['pairs']}, "
              f"클래스 변경 {total['classes_changed']}, 외부 속성 차이 {total['zip_changed_entries']['external_attr']}")
    return 0 if same_content and same_bytes else 1


if __name__ == '__main__':
    try:
        sys.exit(measure())
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError, KeyError) as exc:
        print(f'4.3.2 반복 대조 실패: {exc}', file=sys.stderr)
        sys.exit(2)
