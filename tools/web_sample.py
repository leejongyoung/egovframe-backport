"""공식 웹 예제 두 태그의 고정 ZIP을 새 작업 공간에 풀거나 시험 XML을 대조한다."""

import argparse
import hashlib
import os
import shutil
import stat
import tempfile
from dataclasses import dataclass
from http.client import HTTPException
from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.request import Request, build_opener
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from . import cache, jdks
from .phase2 import ROOT
from .sync import NoRedirect

WORK = ROOT / 'build/phase4/web-sample'
SOURCE = 'https://codeload.github.com/eGovFramework/egovframe-web-sample/zip/'


@dataclass(frozen=True)
class Sample:
    tag: str
    jdk: int
    commit: str
    size: int
    sha256: str


SAMPLES = (
    Sample('v4.3.0', 8, 'd5ec49f233cd6fc3fb0d5c440c50c6925a3a5de9', 132922,
           '08dfe76446b0b9455eeb583e67c5434b2a5bdd442dec7fedc4a405a3237df1bf'),
    Sample('v5.0.0', 17, '158daebd2bfdab951e90ad526c3d2a6b6b42513b', 1317941,
           '7a5072339d2d20ab1df9d0dadd9a0d37176a64c8a203031a44618e5d7a87fefc'),
)
TESTS = {
    'egovframework.example.sample.service.impl.EgovSampleServiceImplTestInsertSampleTest',
    'egovframework.example.sample.service.impl.SampleMapperTestInsertSampleTest',
    'egovframework.example.sample.web.EgovSampleControllerTestAddSampleTest',
}


def verified(stream, sample):
    data = stream.read(sample.size + 1)
    if len(data) != sample.size or hashlib.sha256(data).hexdigest() != sample.sha256:
        raise ValueError(f'{sample.tag}: ZIP 크기 또는 SHA-256 불일치')
    return data


def source(directory, sample, opener):
    name = sample.commit + '.zip'
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        if opener is None:
            raise ValueError(f'{sample.tag}: ZIP 없음 (온라인 수집은 --fetch)') from None
    else:
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError(f'{name}: 일반 파일이 아님')
            return verified(stream, sample)

    url = SOURCE + sample.commit
    request = Request(url, headers={'User-Agent': 'egovframe-backport/1.0 (web sample evidence)'})
    with cache.open_remote(opener, request) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError(f'{sample.tag}: 공식 ZIP 응답 오류')
        data = verified(response, sample)
    with tempfile.NamedTemporaryFile(dir=WORK) as tmp:
        tmp.write(data)
        tmp.flush()
        os.link(tmp.name, name, dst_dir_fd=directory)
    return data


def extract(archive, sample, dest):
    prefix = f'egovframe-web-sample-{sample.commit}/'
    if archive.comment != sample.commit.encode('ascii'):
        raise ValueError(f'{sample.tag}: ZIP 커밋 불일치')
    dest.mkdir()
    for entry in archive.infolist():
        name = entry.orig_filename
        path = PurePosixPath(name.removeprefix(prefix))
        kind = stat.S_IFDIR if entry.is_dir() else stat.S_IFREG
        if (not name.startswith(prefix) or name != entry.filename or '\\' in name or ':' in name
                or path.is_absolute() or '..' in path.parts
                or stat.S_IFMT(entry.external_attr >> 16) not in (0, kind)):
            raise ValueError(f'{sample.tag}: 허용되지 않은 ZIP 항목 {name!r}')
        target = dest / path
        if entry.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as src, target.open('xb') as output:
                shutil.copyfileobj(src, output)

    if sample.tag == 'v5.0.0':
        pom = (dest / 'pom.xml').read_bytes()
        skip = b'<skipTests>true</skipTests>'
        if pom.count(skip) != 1 or pom.count(b'</dependencies>') != 1:
            raise ValueError('v5.0.0: 의존성 또는 Surefire 설정 불일치')
        # 원본 WAR에는 넣지 않는다. 독립적인 MockMvc JVM에는 컨테이너의 EL 구현체가 없다.
        el = b'''<dependency>
            <groupId>org.glassfish.expressly</groupId>
            <artifactId>expressly</artifactId>
            <version>5.0.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>'''
        test_pom = pom.replace(skip, b'<skipTests>false</skipTests>').replace(b'</dependencies>', el)
        with (dest / 'pom-tests.xml').open('xb') as output:
            output.write(test_pom)


def prepare(fetch):
    opener = build_opener(NoRedirect) if fetch else None
    with cache.directory(WORK, fetch) as directory:
        run = Path(tempfile.mkdtemp(prefix='run-', dir=WORK))
        complete = False
        try:
            for sample in SAMPLES:
                with ZipFile(BytesIO(source(directory, sample, opener))) as archive:
                    extract(archive, sample, run / sample.tag)
            (run / 'settings.xml').write_text('<settings/>\n', encoding='utf-8')
            complete = True
            return run
        finally:
            if not complete:
                shutil.rmtree(run)


def check_tests(project, sample):
    reports = project / 'target/surefire-reports'
    expected = {f'TEST-{name}.xml' for name in TESTS}
    if {p.name for p in reports.glob('TEST-*.xml')} != expected:
        raise ValueError(f'{sample.tag}: 원본 시험 3개 클래스의 XML과 불일치')
    for name in sorted(TESTS):
        suite = ET.parse(reports / f'TEST-{name}.xml').getroot()
        cases = suite.findall('testcase')
        java = suite.find("./properties/property[@name='java.version']")
        if (suite.tag != 'testsuite' or suite.get('name') != name or suite.get('tests') != '1'
                or any(suite.get(key) != '0' for key in ('errors', 'failures', 'skipped'))
                or len(cases) != 1 or cases[0].get('classname') != name or cases[0].get('name') != 'test'
                or any(cases[0].find(tag) is not None for tag in ('failure', 'error', 'skipped'))
                or java is None or jdks.major(java.get('value')) != sample.jdk):
            raise ValueError(f'{sample.tag}: {name} 시험 결과 또는 JDK 불일치')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--fetch', action='store_true', help='누락된 ZIP만 공식 HTTPS 주소에서 받기')
    mode.add_argument('--check-tests', type=Path, metavar='RUN', help='기존 작업 공간의 두 Surefire 결과 검사')
    args = parser.parse_args()
    try:
        if args.check_tests is None:
            print(prepare(args.fetch))
        else:
            for sample in SAMPLES:
                check_tests(args.check_tests / sample.tag, sample)
                print(f'{sample.tag} JDK {sample.jdk}: 원본 시험 {len(TESTS)}건 통과')
    except (OSError, HTTPException, ValueError, BadZipFile, ET.ParseError) as exc:
        parser.exit(1, f'웹 예제 확인 실패: {exc}\n')


if __name__ == '__main__':
    main()
