"""센터 공지 1972·FAQ 0944의 상세 목록을 각각 저장소 원장과 대조한다."""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError

from .catalog import LINES, STAGES, require
from .reconcile import FAQ_STAGES, ITEM, MICROMETER, REVIEWED, add, load_csv, parse_faq
from .release_history import bounded, fetch

URLS = {
    'notice': 'https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972',
    'faq': 'https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944',
}
LEDGERS = {'notice': 'history/official.csv', 'faq': 'history/faq.csv'}
HEADINGS = {'1. 실행환경 v5.1.0 (beta-2) 배포': '5.1.0-Beta-2', '2. 실행환경 v4.3.2 배포': '4.3.2'}
BACKPORT = re.compile(r'\(([12])\) 보안 백포팅으로 해소된 취약점 목록\(-egov\.\1 적용, ([0-9]+)건\)')
DEPENDENCY = re.compile(r'\(3\) 의존 라이브러리 버전 변경으로 해소[한된] 취약점 목록\(([0-9]+)건\)')


class BoardBody(HTMLParser):
    """두 문서의 게시물 영역만 읽고 문단과 줄바꿈은 보존한다."""

    def __init__(self):
        super().__init__()
        self.depth = 0
        self.found = self.complete = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == 'div':
            if 'view-body' in (dict(attrs).get('class') or '').split():
                require(not self.found, 'HTML', '게시물 본문 중복')
                self.found = True
                self.depth = 1
            elif self.depth:
                self.depth += 1
        if self.depth:
            require(tag not in ('script', 'style', 'template', 'noscript'), 'HTML', '본문에 비표시 영역 포함')
            if tag in ('br', 'p', 'div', 'li', 'td'):
                self.parts.append('\n')

    def handle_data(self, data):
        if self.depth:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.depth and tag in ('p', 'div', 'li', 'td'):
            self.parts.append('\n')
            if tag == 'div':
                self.depth -= 1
        if tag == 'html' and self.found and not self.depth:
            self.complete = True

    def lines(self, raw):
        self.feed(raw)
        self.close()
        require(self.complete, 'HTML', '게시물 본문 누락 또는 문서 잘림')
        return ''.join(self.parts).splitlines()


def parse_notice(lines):
    rows, declared = {}, {}
    line = stage = None
    for number, raw in enumerate(lines, 1):
        text = ' '.join(raw.split())
        at = f'공지:{number}'
        if re.match(r'[0-9]+\. 실행환경', text):
            line = HEADINGS.get(text.lower())
            require(line, at, '실행환경 제목 확인 필요')
            stage = None
        elif re.match(r'\([0-9]+\)', text):
            require(line, at, '실행환경 제목 누락')
            if match := BACKPORT.fullmatch(text):
                stage, count = f'egov.{match[1]}', int(match[2])
            elif match := DEPENDENCY.fullmatch(text):
                stage, count = 'dependency', int(match[1])
            else:
                raise ValueError(f'{at}: 차수 또는 표기 건수 확인 필요')
            require((line, stage) not in declared, at, f'{line} {stage} 목록 중복')
            declared[line, stage] = count
        elif (stage and text.startswith('-')) or (line and 'CVE-' in text):
            require(stage, at, '조치 목록 밖의 CVE 항목')
            item = ITEM.fullmatch(text)
            require(item, at, f'{line} {stage} 항목 형식 오류')
            add(rows, at, line, stage, item[1], item[2], item[3].upper())
    return rows, declared


def extract(source, raw):
    lines = BoardBody().lines(raw)
    if source == 'notice':
        rows, declared = parse_notice(lines)
        stages = STAGES
    else:
        rows, declared = parse_faq(lines)
        stages = FAQ_STAGES
    counts = Counter((line, detail.stage) for (line, _), detail in rows.items())
    for line in LINES:
        for stage in stages:
            key = line, stage
            require(declared.get(key) == counts[key], source,
                    f"{line} {stage} 표기 {declared.get(key, '없음')} / 목록 {counts[key]}")
    require(rows, source, '상세 목록 없음')
    return rows


def differences(ledger, observed):
    changes = []
    for key in sorted(ledger.keys() | observed.keys()):
        before, after = ledger.get(key), observed.get(key)
        if before != after:
            changes.append({'line': key[0], 'cve': key[1], 'ledger': before and before._asdict(),
                            'observed': after and after._asdict()})
    return changes


def observe(read):
    result, rows = {}, {}
    for source, url in URLS.items():
        ledger = load_csv(LEDGERS[source])
        entry = result[source] = {'url': url, 'ledger': LEDGERS[source], 'status': 'unknown'}
        try:
            rows[source] = extract(source, read(source))
        except HTTPError as exc:
            entry['error'] = f'HTTP {exc.code}'
        except (OSError, HTTPException, UnicodeError, AssertionError) as exc:
            entry['error'] = f'원문 조회 또는 해석 실패: {type(exc).__name__}'
        except ValueError as exc:
            entry['error'] = str(exc)
        else:
            changes = differences(ledger, rows[source])
            entry.update(status='changed' if changes else 'unchanged', rows=len(rows[source]), changes=changes)

    reviewed = result['reviewed'] = {'line': REVIEWED[0], 'cve': REVIEWED[1], 'status': 'unknown',
                                     'expected_faq_only': MICROMETER._asdict()}
    if rows.keys() == URLS.keys():
        retained = REVIEWED not in rows['notice'] and rows['faq'].get(REVIEWED) == MICROMETER
        reviewed['status'] = 'retained' if retained else 'changed'
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--online', action='store_true', help='센터 공개 문서 두 건 조회 허용')
    mode.add_argument('--html', nargs=2, type=Path, metavar=('NOTICE', 'FAQ'), help='저장한 두 HTML로 오프라인 대조')
    parser.add_argument('--strict', action='store_true', help='변경 또는 미확인 시 1로 종료')
    args = parser.parse_args(argv)

    def read(source):
        if args.online:
            return fetch(URLS[source], 'text/html')
        path = args.html[0 if source == 'notice' else 1]
        if not path.is_file():
            raise ValueError('로컬 HTML 파일 필요')
        with path.open('rb') as stream:
            return bounded(stream)

    try:
        result = observe(read)
    except (OSError, csv.Error, ValueError) as exc:
        parser.error(str(exc))
    result['mode'] = 'online' if args.online else 'html'
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return int(args.strict and (result['reviewed']['status'] != 'retained'
                                or any(result[source]['status'] != 'unchanged' for source in URLS)))


if __name__ == '__main__':
    sys.exit(main())
