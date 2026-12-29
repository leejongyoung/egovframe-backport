"""공식 실행환경·웹 예제 릴리스와 센터 공지의 제목, 게시일, URL만 보관·비교한다."""

import argparse
import json
import re
import sys
from datetime import date, datetime
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin
from urllib.request import Request, build_opener

from .provenance import encode, fingerprint, unique_object
from .sync import BUILD, NoRedirect


REPOS = ('egovframe-runtime', 'egovframe-web-sample')
SOURCES = (*REPOS, 'notices')
BOARD = 'https://www.egovframe.go.kr/home/ntt/nttList.do?menuNo=74&bbsId=6'
MAX_BYTES = 4 << 20
NOTICE = re.compile(r'https://www\.egovframe\.go\.kr/home/ntt/nttRead\.do\?'
                    r'(?:pagerOffset=0&searchKey=&searchValue=&)?menuNo=74&bbsId=6&nttId=[1-9][0-9]*')
URLS = {repo: re.compile(f'https://github\\.com/eGovFramework/{repo}/releases/tag/[a-zA-Z0-9][a-zA-Z0-9._-]*')
        for repo in REPOS}
URLS['notices'] = NOTICE


def bounded(stream):
    raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('목록 크기 제한 초과')
    return raw.decode('utf-8')


def fetch(url, media):
    request = Request(url, headers={'Accept': media, 'User-Agent': 'egovframe-backport/1.0 (public release index reader)'})
    with build_opener(NoRedirect).open(request, timeout=20) as response:
        if response.status != 200 or response.headers.get_content_type() != media:
            raise ValueError('공식 목록 응답 상태 또는 형식 오류')
        return bounded(response)


def releases(raw):
    entries = json.loads(raw)
    if not isinstance(entries, list):
        raise ValueError('GitHub 릴리스 배열 필요')
    rows = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get('published_at'), str) or entry.get('draft'):
            raise ValueError('공개 릴리스 정보 오류')
        published = datetime.strptime(entry['published_at'], '%Y-%m-%dT%H:%M:%SZ')
        rows.append({'title': entry.get('name') or entry.get('tag_name'), 'date': published.date().isoformat(),
                     'url': entry.get('html_url')})
    return rows


class NoticeList(HTMLParser):
    """공지 목록의 subject와 ‘작성일’ 바로 뒤 값만 읽는다."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.depth = 0
        self.row = None
        self.field = None
        self.next_field = None

    def handle_starttag(self, tag, attrs):
        if tag == 'div':
            classes = (dict(attrs).get('class') or '').split()
            if self.depth or 'board-list-box' in classes:
                self.depth += 1
            if self.row is not None and 'subject' in classes:
                self.next_field = 'title'
        if not self.depth:
            return
        if tag == 'a':
            if self.row is not None:
                raise ValueError('공지 링크 중첩')
            self.row = {'url': urljoin(BOARD, dict(attrs).get('href', ''))}
        elif self.row is not None and not self.field and (tag == 'b' or (tag == 'p' and self.next_field)):
            self.field = 'label' if tag == 'b' else self.next_field
            self.next_field = None
            self.parts = []

    def handle_data(self, data):
        if self.field:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == 'div':
            self.depth -= 1
        elif self.field and tag == ('b' if self.field == 'label' else 'p'):
            value = ' '.join(''.join(self.parts).split())
            if self.field == 'label':
                if value == '작성일':
                    self.next_field = 'date'
            elif self.field in self.row:
                raise ValueError('공지 제목 또는 게시일 중복')
            else:
                self.row[self.field] = value
            self.field = None
        elif tag == 'a' and self.row is not None:
            self.rows.append(self.row)
            self.row = self.next_field = self.field = None


def notices(raw):
    parser = NoticeList()
    parser.feed(raw)
    parser.close()
    if parser.depth or parser.row is not None:
        raise ValueError('공지 목록 잘림')
    return parser.rows


def index(source, rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError(f'{source}: 목록 누락')
    result = {}
    for row in rows:
        if (not isinstance(row, dict) or row.keys() != {'title', 'date', 'url'}
                or not all(isinstance(value, str) for value in row.values())
                or not row['title'].strip() or not row['title'].isprintable()
                or not URLS[source].fullmatch(row['url'])
                or date.fromisoformat(row['date']).isoformat() != row['date']):
            raise ValueError(f'{source}: 제목·게시일·공식 링크 확인 필요')
        if result.setdefault(row['url'], row) != row:
            raise ValueError(f'{source}: 같은 링크의 기록 불일치')
    return result


def collect():
    data = {}
    for repo in REPOS:
        url = f'https://api.github.com/repos/eGovFramework/{repo}/releases?per_page=30'
        data[repo] = releases(fetch(url, 'application/json'))
    data['notices'] = notices(fetch(BOARD, 'text/html'))
    return data


def snapshot(output, data):
    target = output.resolve()
    if not target.is_relative_to(BUILD) or target.suffix != '.json' or output.is_symlink():
        raise ValueError('출력은 저장소 build/ 아래의 새 .json 파일이어야 합니다.')
    records = {}
    for source in SOURCES:
        items = index(source, data.get(source))
        records[source] = [items[url] for url in sorted(items)]
    digest = fingerprint(encode(records))['sha256']
    payload = encode({'sha256': digest, 'records': records})
    if len(payload) > MAX_BYTES:
        raise ValueError('목록 크기 제한 초과')
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        pending.write_bytes(payload)
        pending.chmod(0o444)
        target.hardlink_to(pending)  # 완성된 파일만 게시하며 동시 실행 시에도 덮어쓰지 않는다.
    return digest


def load(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('로컬 일반 파일 필요')
    with path.open('rb') as stream:
        doc = json.loads(bounded(stream), object_pairs_hook=unique_object)
    if (not isinstance(doc, dict) or doc.keys() != {'sha256', 'records'}
            or not isinstance(doc['records'], dict) or doc['records'].keys() != set(SOURCES)
            or fingerprint(encode(doc['records']))['sha256'] != doc['sha256']):
        raise ValueError('목록 형식 또는 SHA-256 불일치')
    return {source: index(source, doc['records'][source]) for source in SOURCES}


def compare(before, after):
    left, right = load(before), load(after)
    changes = {}
    for source in SOURCES:
        old, new = left[source], right[source]
        changes[source] = {
            'added': [new[url] for url in sorted(new.keys() - old.keys())],
            'missing': [old[url] for url in sorted(old.keys() - new.keys())],
            'changed': [{'before': old[url], 'after': new[url]} for url in sorted(old.keys() & new.keys())
                        if old[url] != new[url]],
        }
    return changes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    save = commands.add_parser('snapshot', help='공개 목록을 한 번씩 조회해 새 JSON으로 저장', allow_abbrev=False)
    save.add_argument('--online', required=True, action='store_true', help='공식 목록 조회 허용')
    save.add_argument('--output', required=True, type=Path)
    diff = commands.add_parser('compare', help='기존 JSON 두 개를 오프라인에서 비교')
    diff.add_argument('before', type=Path)
    diff.add_argument('after', type=Path)
    diff.add_argument('--strict', action='store_true', help='변경이 있으면 JSON 출력 후 1로 종료')
    args = parser.parse_args(argv)
    try:
        if args.command == 'snapshot':
            print(snapshot(args.output, collect()))
            return 0
        changes = compare(args.before, args.after)
        json.dump(changes, sys.stdout, ensure_ascii=False, sort_keys=True, indent=2)
        print()
        return int(args.strict and any(any(group.values()) for group in changes.values()))
    except (OSError, HTTPException, ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
