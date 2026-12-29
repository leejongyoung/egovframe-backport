"""4.3.2 fdl.logging 원본·재포장·재컴파일을 센터 JAR과 대조한다."""

import json
import tempfile
from pathlib import Path

from tools import cache, jar_delta

from .build import BUILD, COMMIT, ROOT, build

MODULE = 'Foundation/org.egovframe.rte.fdl.logging'
JAR = 'org.egovframe.rte.fdl.logging-4.3.2.jar'
ORIGINAL = BUILD / 'phase8/04/source43' / MODULE / 'target'
ARMS = ('repack', 'default', 'private', 'fixed-a', 'fixed-b')

RUN = r'''
module=$1
shift
for arm in "$@"; do
  umask 077
  mkdir "/tmp/$arm"
  tar -xf /source.tar --no-same-permissions -C "/tmp/$arm"
  cd "/tmp/$arm/$module"
  goals=(compile)
  flags=(-Dproject.build.outputTimestamp=2026-11-16T17:42:28Z)
  if [[ $arm == repack ]]; then
    mkdir target
    cp -Rp /classes target/classes
    goals=()
  fi
  if [[ $arm != private ]]; then umask 022; fi
  if [[ $arm == default ]]; then flags=(); fi
  /bin/sh "$maven" -B -o -ntp -s /settings.xml -gs /settings.xml -Dmaven.repo.local=/cache \
    "${flags[@]}" "${goals[@]}" org.apache.maven.plugins:maven-jar-plugin:3.4.1:jar
  cp target/*.jar "/out/$arm.jar"
done
'''


def main():
    pin, = (p for p in cache.runtime_pins(ROOT) if p.relative.name == JAR)
    center = BUILD / 'phase7/center' / pin.relative
    baseline = jar_delta.compare(center, ORIGINAL / JAR)
    if (baseline['official']['bytes'], baseline['official']['sha256']) != (pin.size, pin.sha256):
        raise ValueError('센터 원장 불일치')
    if baseline['rebuilt']['sha256'] != 'b22046bddedf080bcc366cbe30167b1874152bee8575e71b62605a18d0310ed2':
        raise ValueError('후보 판정에 사용한 원본 빌드와 다름')
    root = BUILD / 'phase11/33'
    root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=root))
    print(work, flush=True)
    image = build(work, [MODULE], RUN, [MODULE, *ARMS], [(ORIGINAL / 'classes', 'classes')])
    jars = work / 'jars'
    pairs = {'original': baseline}
    for label in ARMS:
        pair = jar_delta.compare(center, jars / f'{label}.jar')
        if pair['official'] != baseline['official']:
            raise ValueError('센터 입력 변경')
        pairs[label] = pair
    repack = jar_delta.compare(ORIGINAL / JAR, jars / 'repack.jar')
    if not repack['bytecode_match']:
        raise ValueError('원본과 재포장 클래스 불일치')
    repeat = jar_delta.compare(jars / 'fixed-a.jar', jars / 'fixed-b.jar')
    with (work / 'results.json').open('x') as stream:
        json.dump({'commit': COMMIT, 'image': image, 'center': pairs, 'repack_vs_original': repack,
                   'repeat': repeat}, stream, indent=2, sort_keys=True)
    for label, pair in pairs.items():
        print(label, pair['classification'], pair['rebuilt']['sha256'], pair['zip']['changed_counts'])
    print('fixed-a vs fixed-b:', repeat['classification'])


if __name__ == '__main__':
    main()
