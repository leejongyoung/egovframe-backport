"""한 번의 로컬 게시판 검증 결과와 다섯 화면을 오프라인 HTML로 묶는다."""

import argparse
import base64
import hashlib
import json
import re
import struct
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

from . import board_database, report, web_sample
from .board_ci import SCREENS
from .provenance import unique_object


STEPS = {
    'list.png': ('목록', '등록 전 목록',
                 '목록을 연 뒤 카테고리명(Name)으로 이번 시험의 표식을 검색했습니다. 기존 글은 0건이었습니다.',
                 '검색 전 카테고리 목록과 검색 조건, 등록 버튼'),
    'create.png': ('등록', '새 글 입력',
                   '카테고리명에 표식을 넣고 등록자에도 같은 값을 썼습니다. 화면은 등록 버튼을 누르기 전입니다.',
                   '카테고리명, 설명, 등록자를 입력하고 사용여부를 예로 선택한 등록 양식'),
    'detail.png': ('조회', '저장한 글 다시 열기',
                   '표식으로 검색한 한 건을 열었습니다. 수정 화면에서 발급된 ID와 등록자, 카테고리명, 설명, 사용여부를 확인했습니다.',
                   '카테고리ID와 등록자가 표시되고 처음 입력한 값이 남아 있는 수정 양식'),
    'updated.png': ('수정', '수정 후 재조회',
                    '글을 저장한 뒤 목록에서 다시 열었습니다. ID와 등록자는 그대로이고 카테고리명과 설명, 사용여부(예 → 아니오)가 바뀌었습니다.',
                    '같은 카테고리ID에 수정한 제목과 설명, 사용여부 아니오가 표시된 양식'),
    'deleted.png': ('삭제', '삭제 후 두 번 검색',
                    '같은 ID의 글을 삭제한 뒤 카테고리명으로 표식을 검색하고, ID로도 검색했습니다. 두 검색 모두 0건이었으며 화면은 두 번째 결과입니다.',
                    '카테고리ID 검색 결과 0건과 빈 목록'),
}


SAMPLES = {
    'line51': (web_sample.DEV, '웹 예제 개발본 5.1.0', 'Tomcat 10.1'),
    'line43': (web_sample.SAMPLES[0], '웹 예제 v4.3.0 · 실행환경 4.3.2 파생본', 'Tomcat 9'),
}


def read_result(directory, line='line51'):
    if directory.is_symlink() or {p.name for p in directory.iterdir()} != {'result.json', *SCREENS}:
        raise ValueError('한 실행의 result.json과 화면 PNG 5개만 있는 폴더를 지정하세요.')
    for name in ('result.json', *SCREENS):
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'일반 파일이 아닙니다: {name}')
    result = json.loads((directory / 'result.json').read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    if not isinstance(result, dict) or type(result.get('schema')) is not int:
        raise ValueError('게시판 결과 형식 오류')
    fields = {'schema', 'sample', 'war_sha256', 'screens'}
    if result['schema'] == 2:
        engine = result.get('database')
        if (line != 'line51' or not isinstance(engine, str) or engine not in board_database.DRIVERS
                or result.get('driver_sha256') != board_database.DRIVERS[engine][2]):
            raise ValueError('서버 DB와 JDBC 드라이버 근거 불일치')
        fields.update(('database', 'driver_sha256'))
    elif result['schema'] != 1:
        raise ValueError('게시판 결과 형식 오류')
    elif line == 'line43':
        fields.add('servlet_api_removed')
    if (result.keys() != fields or (line == 'line43' and not isinstance(result['servlet_api_removed'], bool))
            or result['sample'] != SAMPLES[line][0].commit):
        raise ValueError('게시판 결과 형식 또는 웹 예제 커밋 불일치')
    screens = result['screens']
    if not isinstance(screens, dict) or screens.keys() != set(SCREENS):
        raise ValueError('게시판 결과의 화면 목록 불일치')
    for digest in (result['war_sha256'], *screens.values()):
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError('SHA-256 형식 오류')
    if len(set(screens.values())) != len(SCREENS):
        raise ValueError('서로 같은 화면이 있습니다.')
    return result


def check_png(data, name):
    # board.py의 Chrome 전체 화면(1440×1000 뷰포트)만 받는다. 텍스트·경로 등 부가 정보는 싣지 않는다.
    invalid = ValueError(f'게시판 화면 PNG 형식 또는 데이터 오류: {name}')
    if not data.startswith(b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR') or len(data) < 45:
        raise invalid
    width, height, depth, color, compression, filtering, interlace = struct.unpack_from('>IIBBBBB', data, 16)
    if (width < 1440 or height < 1000 or depth != 8 or color not in (2, 6)
            or compression or filtering or interlace):
        raise invalid
    stride = 1 + width * (3 if color == 2 else 4)
    decoder = zlib.decompressobj()
    offset, size = 8, 0
    view = memoryview(data)
    while offset + 12 <= len(data):
        length, kind = struct.unpack_from('>I4s', data, offset)
        end = offset + 8 + length
        if end + 4 > len(data) or zlib.crc32(view[offset + 4:end]) != struct.unpack_from('>I', data, end)[0]:
            raise invalid
        if kind == b'IDAT':
            block = view[offset + 8:end]
            try:
                while block:
                    raw = decoder.decompress(block, 65536)
                    # 압축 블록이 행 중간에서 끊겨도 각 행 첫 바이트(필터 번호)를 확인한다.
                    if (decoder.unused_data or size + len(raw) > stride * height
                            or any(value > 4 for value in raw[-size % stride::stride])):
                        raise invalid
                    size += len(raw)
                    block = decoder.unconsumed_tail
            except zlib.error as exc:
                raise invalid from exc
        elif kind == b'IEND':
            if length or end + 4 != len(data) or not decoder.eof or size != stride * height:
                raise invalid
            return width, height
        elif offset != 8 and (size or (kind, length) not in {(b'sRGB', 1), (b'gAMA', 4), (b'cHRM', 32)}):
            raise invalid
        offset = end + 4
    raise invalid


STYLE = '''
.flow {display:flex; gap:18px; flex-wrap:wrap; margin:0; color:#ccdae7}
.flow div {border-left:1px solid #ffffff40; padding-left:18px}
.flow dt {color:inherit; font-size:.86rem}
.flow dd {color:#82efdd; font-weight:700; font-size:1.55rem}
.steps {display:grid; grid-template-columns:repeat(5,1fr); gap:4px; padding:8px}
.steps a {display:flex; align-items:center; justify-content:center; gap:10px; padding:12px 0;
  color:var(--ink); font-size:1rem; font-weight:650; border-radius:8px}
.steps a:hover {background:#ecf8f6; text-decoration:none}
.steps span,h2 span {color:var(--accent); font-size:.93rem; letter-spacing:.05em}
figure,#scope {margin:20px 0 0; padding:22px 24px; scroll-margin-top:16px}
figure:target {border-color:var(--accent)}
figcaption {display:grid; grid-template-columns:1fr auto; gap:6px 18px; align-items:center}
h2 span {margin-right:12px}
figcaption p {grid-column:1/-1; color:var(--muted)}
label {display:flex; align-items:center; gap:7px; cursor:pointer; color:var(--accent); padding:5px 0}
label input {accent-color:var(--accent); width:17px; height:17px; margin:0; cursor:pointer}
.frame {overflow:auto; border:1px solid var(--rule); border-radius:8px; margin:18px 0 10px}
img {display:block; width:100%; height:auto}
@media screen {figure:has(input:checked) img {width:auto}}
.hash {display:flex; gap:8px 14px; flex-wrap:wrap; align-items:baseline; color:var(--muted); font-size:.85rem}
code {font: .89em/1.6 ui-monospace,monospace; word-break:break-all}
#scope p {margin:8px 0}
#scope dl {grid-template-columns:8em minmax(0,1fr); border-top:1px solid var(--rule); padding-top:12px}
@media screen and (max-width:900px) {
  .flow {margin-top:20px}
  .flow div:first-child {padding-left:0; border:0}
}
@media screen and (max-width:620px) {
  .steps {padding:5px}
  .steps a {flex-direction:column; gap:1px; padding:6px 0}
  figure,#scope {padding:15px 12px; margin-top:14px}
  figcaption {gap:6px 8px}
  h2 span {margin-right:6px}
  .frame {margin:12px 0}
  .hash,#scope dl {display:grid; grid-template-columns:1fr; gap:3px}
  #scope dd {margin-bottom:6px}
  .flow {gap:10px}
  .flow div {padding-left:10px}
}
@page {@bottom-left {content:'egovframe-backport  /  심플 게시판 실행 보고서'}}
@media print {
  .steps,.flow,label {display:none}
  .panel {border:none; box-shadow:none}
  figure,#scope {padding:4mm 0 0; margin:4mm 0 0; border-top:1pt solid var(--ink); border-radius:0; break-inside:avoid}
  figure + figure {break-before:page}
  .frame {margin:4mm 0 2mm; overflow:visible}
  img {max-height:145mm; object-fit:contain}
  #scope p {margin:1mm 0}
  #scope dl {padding-top:2mm}
}
'''


def page(directory, result, line):
    _, label, server = SAMPLES[line]
    database = '내장 HSQLDB'
    if result['schema'] == 2:
        database = '임시 ' + board_database.NAMES[result['database']]
        label += ' · ' + database
    if line == 'line43':
        label += ' · Servlet API 2종 제외' if result['servlet_api_removed'] else ' · 기준 WAR'
    links = ''.join(f'<a href="#step-{i}"><span>{i:02}</span>{STEPS[name][0]}</a>'
                    for i, name in enumerate(SCREENS, 1))
    yield f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>심플 게시판 실행 보고서 · {label}</title>
<style>{report.STYLE}{STYLE}</style></head>
<body id="top"><header><div class="wrap">
<nav aria-label="보고서 바로가기"><span class="brand"><svg aria-hidden="true" width="27" height="27" viewBox="0 0 28 28" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M2 8l12-6 12 6-12 6zM2 14l12 6 12-6M2 20l12 6 12-6"/></svg>egovframe-backport</span>
<span>{label}</span><a href="#scope">검증 범위와 해시</a></nav>
<div class="hero"><div><h1>심플 게시판 실행 보고서 <span class="edition">CRUD 통과</span></h1>
<p>로컬에서 글 한 건을 등록하고 조회·수정한 뒤, 같은 글을 다시 열어 삭제했습니다.</p></div>
<dl class="flow" aria-label="검색 결과"><div><dt>등록 후</dt><dd>1건</dd></div><div><dt>수정 후</dt><dd>1건</dd></div>
<div><dt>삭제 후 · Name / ID</dt><dd>0건 / 0건</dd></div></dl></div></div></header>
<main class="wrap"><nav class="panel steps" aria-label="검증 단계">{links}</nav>'''
    for i, name in enumerate(SCREENS, 1):
        data = (directory / name).read_bytes()
        digest = result['screens'][name]
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'화면 SHA-256 불일치: {name}')
        width, height = check_png(data, name)
        _, title, description, alt = STEPS[name]
        yield f'''<figure class="panel" id="step-{i}">
<figcaption><h2 id="title-{i}"><span>{i:02}</span>{title}</h2>
<label><input type="checkbox" aria-label="{title} 원본 크기">원본 크기</label><p>{description}</p></figcaption>
<div class="frame" tabindex="0" role="region" aria-labelledby="title-{i}">
<img alt="{alt}" width="{width}" height="{height}" src="data:image/png;base64,{base64.b64encode(data).decode('ascii')}"></div>
<p class="hash"><b>{name} · SHA-256</b><code>{digest}</code></p></figure>'''
    yield f'''<section class="panel" id="scope"><h2>검증 범위와 해시</h2>
<p>로컬 {server} · {database} 환경에서 실행한 Chrome 정상 기능 시험입니다.
운영 DB나 다른 버전의 동작을 확인한 결과가 아니며 보안 조치나 공식 배포 승인을 뜻하지 않습니다.</p>
<p>다섯 화면은 실행 기록의 SHA-256과 일치합니다. WAR 해시는 실행 때 기록한 값으로, 이 보고서에서 WAR를 다시 검사하지는 않았습니다.</p>
<dl><dt>웹 예제 커밋</dt><dd><code>{result['sample']}</code></dd>
<dt>WAR SHA-256</dt><dd><code>{result['war_sha256']}</code></dd></dl></section></main>
<footer class="wrap"><p>비공식 로컬 검증 · 화면을 크게 보려면 원본 크기를 선택하고 화면 안에서 스크롤하세요.</p><a href="#top">맨 위로 ↑</a></footer>
</body></html>'''


def write_report(directory, output, line='line51'):
    if output.suffix != '.html' or output.is_symlink() or output.resolve().is_relative_to(directory.resolve()):
        raise ValueError('화면 폴더 밖의 .html 파일을 지정하세요.')
    result = read_result(directory, line)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        pending = Path(temp) / output.name
        with pending.open('w', encoding='utf-8', newline='\n') as stream:
            for section in page(directory, result, line):
                print(section, file=stream)
        pending.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--line', choices=SAMPLES, default='line51', help='게시판 실행에 사용한 계열')
    parser.add_argument('--screenshots', type=Path, required=True, help='게시판 검증 결과 폴더')
    parser.add_argument('--output', type=Path, required=True, help='오프라인 HTML 경로')
    args = parser.parse_args()
    try:
        write_report(args.screenshots, args.output, args.line)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'게시판 보고서 생성 실패: {exc.strerror if isinstance(exc, OSError) else exc}\n')
    print('게시판 보고서 생성 완료 · PNG 5개 SHA-256 일치')


if __name__ == '__main__':
    main()
