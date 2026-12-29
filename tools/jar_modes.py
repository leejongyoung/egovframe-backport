"""재빌드 대조군의 ZIP 외부 속성·항목 순서와 파일 내용 차이를 분리한다."""

import argparse
import json
import stat
import zlib
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile

from . import cache, jar_compare, phase2, rebuild_report


def attributes(entry):
    raw = entry.external_attr
    result = {'create_system': entry.create_system, 'external_attr': f'{raw:08x}',
              'low_word': f'{raw & 0xffff:04x}'}
    if entry.create_system == 3:
        mode = raw >> 16
        result.update(file_type=f'{stat.S_IFMT(mode):06o}', permissions=f'{stat.S_IMODE(mode):04o}')
    return result


def section(entry):
    if entry.is_dir():
        return 'directories'
    name = entry.filename
    group = jar_compare.kind(name)
    return name.rsplit('/', 1)[-1] if group == 'metadata' else group


def classify(left, right):
    layout = jar_compare.zip_changes(left, right)
    counts = layout['changed_counts']
    del counts['date_time'], counts['local_date_time']
    counts.update(create_version=0, extract_version=0)
    content = {}
    for group in jar_compare.KINDS:
        diff = jar_compare.differences(left.files[group], right.files[group])
        if any(diff.values()):
            content[group] = diff
    same_paths = left.entries.keys() == right.entries.keys()
    identical = left.summary['sha256'] == right.summary['sha256']
    groups = {}
    for name, a in left.entries.items():
        b = right.entries.get(name)
        if b is None:
            continue
        key = section(a), a.create_system, a.external_attr, b.create_system, b.external_attr
        if key not in groups:
            groups[key] = {'section': key[0], 'official': attributes(a), 'rebuilt': attributes(b), 'paths': []}
        groups[key]['paths'].append(name)
        for field in ('create_version', 'extract_version'):
            counts[field] += getattr(a, field) != getattr(b, field)
    return {
        'official': left.summary, 'rebuilt': right.summary,
        'classification': 'content' if content else 'identical' if identical else 'archive_only',
        'content': content, 'same_paths': same_paths,
        'official_only': {n: attributes(left.entries[n]) for n in sorted(left.entries.keys() - right.entries.keys())},
        'rebuilt_only': {n: attributes(right.entries[n]) for n in sorted(right.entries.keys() - left.entries.keys())},
        'common_entries': layout['common_entries'], 'attributes': list(groups.values()),
        'changed_counts': counts, 'archive_comment_changed': layout['comment_changed'],
        'recompressed': layout['recompressed'],
        **{f'{order}_order': {'common_equal': not layout[f'{order}_order_changed'],
                             'full_equal': same_paths and not layout[f'{order}_order_changed']}
           for order in ('central', 'local')},
    }


def summarize(pairs):
    counts = Counter()
    modes = Counter()
    for pair in pairs:
        counts.update(pair['changed_counts'])
        for group in pair['attributes']:
            a, b = group['official'], group['rebuilt']
            modes[group['section'], a.get('permissions'), b.get('permissions')] += len(group['paths'])
    return {
        'pairs': len(pairs), 'classification': Counter(p['classification'] for p in pairs),
        'common_entries': sum(p['common_entries'] for p in pairs), 'changed_counts': counts,
        'same_paths': sum(p['same_paths'] for p in pairs),
        'archive_comment_changed': sum(p['archive_comment_changed'] for p in pairs),
        **{order: {scope: sum(p[order][scope] for p in pairs) for scope in ('common_equal', 'full_equal')}
           for order in ('central_order', 'local_order')},
        'permissions': [{'section': section, 'official': a, 'rebuilt': b, 'count': count}
                        for (section, a, b), count in modes.items()],
    }


def report(matched, repository, line43, line51):
    roots = {phase2.CURRENT['4.3.2']: ('4.3.2', line43), phase2.CURRENT['5.1.0-Beta-2']: ('5.1.0', line51)}
    pins = {':'.join(p.gav): p for p in cache.runtime_pins(phase2.ROOT)
            if p.suffix == '.jar' and p.gav[2] in ('4.3.2', '5.1.0')}
    result = {}
    for line in matched['lines']:
        tag = line['tag']
        version, root = roots.pop(tag)
        root = root.resolve(strict=True)
        pairs = []
        for row in line['modules']:
            if row['binary'] is None:
                continue
            gav = row['gav']
            pin = pins.pop(gav)
            if pin.gav[2] != version or row['official']['status'] != 'verified':
                raise ValueError('대조군 좌표 또는 확인 상태 오류')
            official = repository / pin.relative
            rebuilt = root / row['path'] / 'target' / pin.relative.name
            if (not rebuilt.is_relative_to(root) or rebuilt.resolve() != rebuilt
                    or official.samefile(rebuilt)):
                raise ValueError('재빌드 경로 오류')
            a, b = jar_compare.inventory(official), jar_compare.inventory(rebuilt)
            if (a.summary['sha256'] != pin.sha256 or a.summary['bytes'] != pin.size
                    or any(inv.summary[k] != row[side][k] for k in ('sha256', 'bytes')
                           for inv, side in ((a, 'official'), (b, 'target')))):
                raise ValueError('원장 또는 재빌드 기록과 다른 JAR')
            pairs.append({'gav': gav, **classify(a, b)})
        result[tag] = {'summary': summarize(pairs), 'pairs': pairs}
    if roots or pins:
        raise ValueError('대조군 누락')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('matched', 'repository', 'line43', 'line51', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if (args.output.suffix != '.json' or args.output.is_symlink()
                or args.output.exists() and args.output.samefile(args.matched)):
            parser.error('입력 기록과 다른 별도 JSON 파일을 지정하세요.')
        matched = json.loads(args.matched.read_text(encoding='utf-8'))
        result = report(matched, args.repository, args.line43, args.line51)
        rebuild_report.save(args.output, result)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        parser.exit(2, f'ZIP 속성 대조 실패({type(exc).__name__}): 원장·대조군 기록과 입력 경로를 확인하세요.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
