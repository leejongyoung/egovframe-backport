"""실행환경 4.3.2 웹 예제에서 Servlet API를 담은 JAR 두 개만 뺀 로컬 비교용 WAR를 만든다."""

import argparse
import csv
import re
import shutil
from copy import copy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import web43, web_sample
from .sbom import sha256


LIB = 'WEB-INF/lib/'
SERVLET = 'javax/servlet/Servlet.class'
VERSIONED_SERVLET = re.compile(r'META-INF/versions/[0-9]+/' + re.escape(SERVLET))
# 2026-12-29 기준 빌드의 Maven 캐시와 WAR 양쪽에서 일치해야 한다.
PROVIDERS = {
    'javaee-api-8.0.1.jar': '8c81515555e9be70f3760af53075dcc4fbbf4ca5f882fb1cb28fa113437d977d',
    'servlet-api-2.5.jar': 'c658ea360a70faeeadb66fb3c90a702e4142a0ab7768f9ae9828678e0d9ad4dc',
}
REMOVED = frozenset(LIB + name for name in PROVIDERS)


def checked_baseline(run):
    project = run / web43.SAMPLE.tag
    with web43.source() as archive:
        derived = web43.check_source(project, archive)
    web_sample.check_tests(project, web43.SAMPLE)
    expected = web43.pins()
    classpath = web43.check_classpath(project, run / 'maven', expected)
    libraries, servlet = web43.check_war(project, derived, expected, classpath)
    if libraries != 61 or servlet != sorted(PROVIDERS):
        raise ValueError('기준 WAR의 JAR 61개 또는 Servlet 제공 JAR 두 개가 관측값과 다릅니다.')
    for name, digest in PROVIDERS.items():
        if sha256(classpath[name]) != digest:
            raise ValueError(f'제외 대상 JAR의 SHA-256 불일치: {name}')
    return project / 'target' / web43.WAR


def entry_names(war):
    names = {item.filename for item in war.infolist()}
    if len(names) != len(war.infolist()):
        raise ValueError(f'WAR에 중복 경로가 있습니다: {war.filename}')
    return names


def check_variant(baseline, variant):
    """검증된 기준 WAR와 실제 비교본을 대조한다. 재압축한 ZIP 자체가 아닌 항목 내용을 비교한다."""
    with ZipFile(baseline) as original, ZipFile(variant) as trial:
        names = entry_names(original)
        retained = entry_names(trial)
        if not REMOVED <= names or names - REMOVED != retained:
            raise ValueError('비교본은 기준 WAR에서 지정한 JAR 두 개만 제외해야 합니다.')
        for name in REMOVED:
            with ZipFile(BytesIO(original.read(name))) as jar:
                if SERVLET not in jar.namelist():
                    raise ValueError(f'제외 대상에 Servlet 클래스가 없습니다: {name}')
        if 'WEB-INF/classes/' + SERVLET in retained:
            raise ValueError('WEB-INF/classes에 javax.servlet.Servlet이 남아 있습니다.')
        for item in trial.infolist():
            name = item.filename
            data = trial.read(item)
            if original.read(name) != data:
                raise ValueError(f'비교본의 항목 내용 변경: {name}')
            if name.startswith(LIB) and name.lower().endswith('.jar'):
                with ZipFile(BytesIO(data)) as jar:
                    if any(entry.filename == SERVLET or VERSIONED_SERVLET.fullmatch(entry.filename)
                           for entry in jar.infolist()):
                        raise ValueError(f'javax.servlet.Servlet이 남아 있습니다: {name}')
        return len(retained)


def create_variant(baseline, output):
    if output.suffix != '.war' or output.exists() or output.is_symlink():
        raise ValueError('기존 파일이 아닌 새 .war 경로를 지정하세요.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as work:
        pending = Path(work) / output.name
        with ZipFile(baseline) as original, ZipFile(pending, 'x') as trial:
            trial.comment = original.comment
            for item in original.infolist():
                if item.filename not in REMOVED:
                    # 쓰기 쪽에서 ZipInfo의 오프셋·CRC를 갱신하므로 입력과 공유하지 않는다.
                    with original.open(item) as src, trial.open(copy(item), 'w') as dst:
                        shutil.copyfileobj(src, dst)
        retained = check_variant(baseline, pending)
        # 대조가 끝난 파일만 공개하며, 검사 도중 생긴 기존 경로도 덮어쓰지 않는다.
        output.hardlink_to(pending)
    return retained


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path, help='tools.web43의 빌드 작업 공간 (RUN/maven 사용)')
    parser.add_argument('--output', required=True, type=Path, help='작업 공간 밖의 새 비교본 .war')
    args = parser.parse_args()
    try:
        run = args.run.resolve()
        if args.output.resolve().is_relative_to(run):
            raise ValueError('기준 빌드 작업 공간 밖에 비교본을 저장하세요.')
        baseline = checked_baseline(run)
        retained = create_variant(baseline, args.output)
        for path in (baseline, args.output):
            print(f'{path} · {path.stat().st_size}바이트 · SHA-256 {sha256(path)}')
    except (OSError, ValueError, csv.Error, BadZipFile, ET.ParseError) as exc:
        parser.exit(1, f'Servlet 비교본 생성 실패: {exc}\n')
    print(f'제외: {", ".join(sorted(REMOVED))}')
    print(f'나머지 {retained}개 항목 내용 일치 · JAR 61 → 59개 · javax.servlet.Servlet 제공 JAR 2 → 0개')


if __name__ == '__main__':
    main()
