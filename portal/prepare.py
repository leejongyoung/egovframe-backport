"""공개 원본을 확인하고 비교 시험과 별개의 Maven 작업 트리를 준비합니다."""

import hashlib
from pathlib import Path
import shutil
import tarfile
from urllib.request import urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
TRANSITION = ROOT / 'verification/transition'
BUILD = ROOT / 'build/portal'
RUNTIME = '617153f5854ed707b93a3783f2b95743035460b1'
COMMON = '54857d52704e78776cddc2a85a6a86feadc9cb22'
STARTERS = ('access', 'security', 'logging', 'crypto')
COMPONENTS = (
    'api/CmmnDetailCodeItem', 'api/EgovCmmnDetailCodeLookupService',
    'ccm/cde/entity/CmmnDetailCode', 'ccm/cde/entity/CmmnDetailCodeId',
    'ccm/cde/repository/EgovCmmnDetailCodeManageRepository',
    'ccm/cde/service/impl/EgovCmmnDetailCodeLookupServiceImpl',
)


def archive(repository, revision, digest):
    cache = ROOT / 'build/inputs' / f'{revision}.tar.gz'
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        url = f'https://codeload.github.com/eGovFramework/{repository}/tar.gz/{revision}'
        with urlopen(url, timeout=60) as response, cache.open('wb') as output:
            shutil.copyfileobj(response, output)
    with cache.open('rb') as source:
        actual = hashlib.file_digest(source, 'sha256').hexdigest()
    if actual != digest:
        raise ValueError(f'{repository} 원본 SHA-256 불일치: {actual}. {cache}의 출처를 확인하세요.')
    return tarfile.open(cache)


def copy_member(source, member, target):
    if not member.isfile() or '..' in Path(member.name).parts:
        raise ValueError(member.name)
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.extractfile(member) as data, target.open('xb') as output:
        shutil.copyfileobj(data, output)


def prepare():
    if BUILD.exists():
        shutil.rmtree(BUILD)
    app = BUILD / 'app'
    shutil.copytree(TRANSITION / 'portal/src/main', app / 'src/main')
    shutil.copytree(ROOT / 'portal/src', app / 'src', dirs_exist_ok=True)
    shutil.copyfile(ROOT / 'portal/pom.xml', app / 'pom.xml')
    test = Path('src/test/java/org/egovframe/backport/portal/PortalFlowTest.java')
    shutil.copyfile(TRANSITION / 'portal' / test, app / test)

    parent = ET.parse(TRANSITION / 'pom.xml')
    ET.register_namespace('', 'http://maven.apache.org/POM/4.0.0')
    props = parent.find('{*}properties')
    props.find('{*}boot.version').text = '3.5.16'
    # JDK 23 이상에서도 네 스타터와 공통컴포넌트의 Lombok 처리를 명시합니다.
    ET.SubElement(props, 'maven.compiler.proc').text = 'full'
    modules = ET.SubElement(parent.getroot(), 'modules')
    for name in (*STARTERS, 'app'):
        ET.SubElement(modules, 'module').text = name
    parent.write(BUILD / 'pom.xml', encoding='utf-8')
    paths = {'Foundation/org.egovframe.rte.fdl.cmmn/src/main/': app / 'src/main'}
    for name in STARTERS:
        template = TRANSITION / 'starters' / name
        module = BUILD / name
        shutil.copytree(template / 'src/test', module / 'src/test')
        shutil.copyfile(template / 'pom.xml', module / 'pom.xml')
        paths[f'Boot/org.egovframe.boot.starter.{name}/src/'] = module / 'src'

    with archive('egovframe-runtime', RUNTIME, 'c3b74ca888a2492bbd0f6b9d401f6f872a6f45149cb55dfb00f93751eb647379') as source:
        for member in source:
            if member.isdir():
                continue
            path = member.name.removeprefix(f'egovframe-runtime-{RUNTIME}/')
            for prefix, dest in paths.items():
                if path.startswith(prefix):
                    copy_member(source, member, dest / path[len(prefix):])
        copy_member(source, source.getmember(f'egovframe-runtime-{RUNTIME}/LICENSE'), app / 'src/main/resources/META-INF/LICENSE-runtime')

    with archive('egovframe-modulith-common-components', COMMON, 'febeed5d329a0760242a6e24394a20745350b3a7e111f2f28d350b41567301f6') as source:
        base = f'egovframe-modulith-common-components-{COMMON}'
        for name in COMPONENTS:
            path = f'src/main/java/egovframework/com/sym/{name}.java'
            copy_member(source, source.getmember(f'{base}/{path}'), app / path)
        copy_member(source, source.getmember(f'{base}/LICENSE'), app / 'src/main/resources/META-INF/LICENSE-common-components')


if __name__ == '__main__':
    prepare()
