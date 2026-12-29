"""실행환경 기술 회신의 게시 이력과 빌드 근거를 오프라인으로 대조한다."""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from . import maven_changes, phase2, provenance


ROUNDS = {
    ('spring-modules-validation', '0.9'): ('4.3.2',),
    ('org.egovframe.rte.ptl.mvc', '4.3.2'): ('4.3.2',),
    ('egovframe-rte-ptl-mvc', '5.1.0'): ('Beta', 'Beta-2'),
}
TIME = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}'
                  r'(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])')


def scope():
    _, pins = maven_changes.supplier_scope(phase2.ROOT)
    selected = {url: pin for url, pin in pins.items() if pin.gav[1:] in ROUNDS}
    expected = {(gav, suffix) for gav in ROUNDS for suffix in ('.pom', '-sources.jar', '.jar')}
    if {(pin.gav[1:], pin.suffix) for pin in selected.values()} != expected:
        raise ValueError('기술 회신 대조 대상 누락 또는 변경')
    return selected


def fields(obj, expected, label):
    if not isinstance(obj, dict) or obj.keys() != expected:
        raise ValueError(f'{label}: 필수 항목 누락 또는 범위 밖 항목')


def text(value, label):
    if (not isinstance(value, str) or not value.strip() or not value.isprintable()
            or value.strip().lower() in {'unknown', 'n/a', 'tbd', '-', '미확인', '비공개', '확인 불가'}):
        raise ValueError(f'{label}: 확인 가능한 기록 필요')
    return value


def link(value, label):
    parts = urlsplit(text(value, label))
    if (not re.fullmatch(r'https://[a-zA-Z0-9.-]+/\S+', value) or not parts.path.strip('/')
            or not parts.hostname or '.' not in parts.hostname or '\\' in value or parts.query
            or any(not re.fullmatch('[a-z0-9](?:[a-z0-9-]*[a-z0-9])?', part)
                   for part in parts.hostname.split('.'))):
        raise ValueError(f'{label}: 공개 HTTPS 근거 주소 필요')


def timestamp(value):
    if not isinstance(value, str) or not TIME.fullmatch(value) or value.endswith('-00:00'):
        raise ValueError('시각과 명시적 시간대 필요')
    return datetime.fromisoformat(value)


def check_build(build):
    fields(build, {'origin', 'repository', 'commit', 'cwd', 'commands'}, '빌드')
    link(build['origin'], '빌드 근거')
    link(build['repository'], '소스 저장소')
    commit = text(build['commit'], '커밋')
    if not re.fullmatch('[0-9a-f]{40}', commit) or commit == '0' * 40:
        raise ValueError('빌드 전체 커밋 필요')
    text(build['cwd'], '작업 위치')
    if not isinstance(build['commands'], list) or not build['commands']:
        raise ValueError('실행 순서대로 명령 필요')
    for command in build['commands']:
        text(command, '빌드 명령')


def check_file(history, pin, replied, builds, used):
    rounds = ROUNDS[pin.gav[1:]]
    fields(history, set(rounds), '차수별 게시 이력')
    previous = None
    last_time = None
    for name in rounds:
        events = history[name]
        if name == 'Beta' and events == 'unpublished':
            continue
        if name == 'Beta-2' and events == 'retained' and previous is not None:
            continue
        if not isinstance(events, list) or not events:
            raise ValueError('게시 기록 누락 또는 이전 게시 건 없는 유지')
        for event in events:
            keys = {'action', 'published_at', 'sha256', 'bytes', 'build'}
            if previous is not None:
                keys.update(('previous_sha256', 'reason'))
            fields(event, keys, '게시 건')
            if previous is None:
                if event['action'] != 'initial':
                    raise ValueError('최초 게시 건 필요')
            else:
                if event['action'] != 'repost' or event['previous_sha256'] != previous['sha256']:
                    raise ValueError('재게시 또는 이전 해시 연결 오류')
                text(event['reason'], '재게시 사유')
            published = timestamp(event['published_at'])
            if published > replied or (last_time is not None and published <= last_time):
                raise ValueError('게시 순서 또는 회신일 오류')
            digest = text(event['sha256'], '게시 해시')
            if (not maven_changes.SHA.fullmatch(digest) or digest == '0' * 64
                    or type(event['bytes']) is not int or event['bytes'] <= 0
                    or (previous and digest == previous['sha256'] and event['bytes'] != previous['bytes'])):
                raise ValueError('게시 파일 해시 또는 크기 오류')
            build = text(event['build'], '빌드 식별자')
            if build not in builds:
                raise ValueError('연결한 빌드 기록 누락')
            used.add(build)
            last_time, previous = published, event
    if previous['sha256'] != pin.sha256 or previous['bytes'] != pin.size:
        raise ValueError('최종 게시본과 원장 불일치')


def validate(raw, pins):
    doc = json.loads(raw, object_pairs_hook=provenance.unique_object)
    fields(doc, {'issuer', 'origin', 'replied_at', 'builds', 'files'}, '기술 회신')
    text(doc['issuer'], '발행 주체')
    link(doc['origin'], '회신 출처')
    replied = timestamp(doc['replied_at'])
    builds = doc['builds']
    if not isinstance(builds, dict) or not builds:
        raise ValueError('빌드 기록 누락')
    for key, build in builds.items():
        text(key, '빌드 식별자')
        check_build(build)
    files = doc['files']
    fields(files, pins.keys(), 'V43·M43·M51 파일 URL')
    used = set()
    for url, pin in pins.items():
        try:
            check_file(files[url], pin, replied, builds, used)
        except ValueError as exc:
            raise ValueError(f'{pin.relative.name}: {exc}') from exc
    if used != builds.keys():
        raise ValueError('대상 파일에 연결하지 않은 빌드')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='기술 회신 JSON (생략하면 미제공)')
    args = parser.parse_args(argv)
    try:
        pins = scope()
        if args.input is None or not args.input.is_file():
            print(f'회신 파일 미제공 · 0/{len(pins)} · HOLD')
            return 1
        validate(args.input.read_bytes(), pins)
    except (OSError, ValueError, RecursionError) as exc:
        print(f'회신 대조 실패 · HOLD: {exc}')
        return 1
    print(f'회신 형식·최종 게시본 대조 {len(pins)}/{len(pins)} · 진위·재현 미확인 · HOLD')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
