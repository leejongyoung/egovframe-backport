"""Reconcile published Spring fixes with existing core reviews; never assign decisions."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from . import catalog, reviews, sync, triage

META = ("published", "project", "severity")


def snapshot(path, scope):
    raw = path.read_bytes()
    records = json.loads(raw)
    if not isinstance(records, list) or not all(
        isinstance(row, dict) and isinstance(row.get("cve"), str) for row in records
    ):
        raise ValueError("tools.sync의 권고 객체 배열 필요")
    selected = [row for row in records if row.get("cve") in scope]
    rows = triage.disclosures(selected, date.min)
    return hashlib.sha256(raw).hexdigest(), {row["cve"]: row for row in rows}


def fixes(span):
    items = span.get("fixes", [])
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("fixes: 수정판 객체 배열 필요")
    for item in items:
        availability = sync.text(item, "availability") if "availability" in item else None
        yield sync.text(item, "version"), availability


def project(row, ledger):
    """Compare against the original pins, including the lines previously outside the ranges."""
    values = {key: row[key] for key in META}
    values["artifacts"] = sorted(set(row.get("artifacts", [])))
    limited = set()
    oss = set()
    spans = []
    for span in row["versions"]:
        releases = list(fixes(span))
        if not releases or any(not kind for _, kind in releases):
            limited.add("oss_fixes")
        oss.update(version for version, kind in releases if kind == "oss")
        lower = triage.number(span["introduced"]) if "introduced" in span else (0, 0, 0, 0)
        upper = triage.number(span.get("last-affected"))
        if lower is None or upper is None or lower > upper:
            limited.add("versions")
            continue
        spans.append((lower, upper, span, releases))
    if not row["versions"]:
        limited.add("oss_fixes")
    values["oss_fixes"] = sorted(oss)
    if not spans or "versions" in limited or row["project"] != ledger["project"]:
        limited.add("versions")
        return values, sorted(limited)

    for suffix in catalog.LINES.values():
        target = triage.number(ledger[f"version_{suffix}"])
        if target is None:
            limited.add(f"version_{suffix}")
            continue
        ranges, modules, labels = set(), set(), set()
        for lower, upper, span, releases in spans:
            if lower <= target <= upper:
                ranges.add(f"{span.get('introduced', '이전')} ~ {span['last-affected']}")
                modules.update(span.get("artifacts", values["artifacts"]))
                if not releases or any(not kind for _, kind in releases):
                    limited.add(f"fixes_{suffix}")
                labels.update(f"{version} ({kind or '?'})" for version, kind in releases)
        values[f"range_{suffix}"] = sorted(ranges)
        values[f"modules_{suffix}"] = sorted(modules)
        values[f"fixes_{suffix}"] = sorted(labels)
    return values, sorted(limited)


def recorded(row, field):
    if field in META:
        return row[field]
    separator = " / " if "fixes" in field else "; " if field.startswith("range_") else ", "
    return sorted(set(row[field].split(separator))) if row[field] else []


def revision_fields(row):
    """Ignore ordering but retain each range's own module and support information."""
    fields = {key: row[key] for key in META}
    fields["artifacts"] = sorted(row.get("artifacts", []))
    spans = []
    for span in row["versions"]:
        item = {key: sync.text(span, key) for key in ("introduced", "last-affected") if key in span}
        if "artifacts" in span:
            item["artifacts"] = sorted(span["artifacts"])
        item["fixes"] = sorted(
            ({"version": version, "availability": kind} for version, kind in fixes(span)),
            key=lambda release: (release["version"], release["availability"] or ""),
        )
        spans.append(item)
    fields["versions"] = sorted(spans, key=json.dumps)
    return fields


def revisions(before, after):
    if before is None or after is None:
        return {} if before is after else {"present": {"before": bool(before), "after": bool(after)}}
    old, new = revision_fields(before), revision_fields(after)
    return {key: {"before": old[key], "after": new[key]} for key in old if old[key] != new[key]}


def reconcile(ledger, row):
    result = {"cve": ledger["cve"], "advisory": ledger["advisory"],
              "lines": {line: {"version": ledger[f"version_{s}"], "source": ledger[f"source_{s}"],
                               "decision": ledger[f"decision_{s}"]} for line, s in catalog.LINES.items()}}
    if row is None:
        return dict(result, comparison="missing")
    values, limited = project(row, ledger)
    differences = {}
    for field, value in values.items():
        expected = recorded(ledger, field)
        if field not in limited and expected != value:
            differences[field] = {"ledger": expected, "spring": value}
    comparison = "changed" if differences else "limited" if limited else "same"
    return dict(result, comparison=comparison, spring=values, differences=differences, limited=limited)


def report(source, previous=None):
    _, current, _ = catalog.load()
    reviews.load_reviews(current)
    scope = {row["cve"]: row for row in catalog.select(current, "core")}
    digest, latest = snapshot(source, scope)
    data = {"index": sync.INDEX, "input_sha256": digest}
    if previous:
        data["previous_sha256"], baseline = snapshot(previous, scope)
    results = []
    for cve, ledger in sorted(scope.items()):
        row = latest.get(cve)
        result = reconcile(ledger, row)
        if previous:
            result["revisions"] = revisions(baseline.get(cve), row)
        results.append(result)
    counts = Counter(r["comparison"] for r in results)
    data["summary"] = {key: counts[key] for key in ("same", "changed", "limited", "missing")}
    data["records"] = results
    return data


def generate(source, output, previous=None):
    target = output.resolve()
    if not target.is_relative_to(sync.BUILD) or target.suffix != ".json" or output.is_symlink():
        raise ValueError("출력은 저장소 build/ 아래의 .json 파일이어야 합니다.")
    if any(path and path.resolve() == target for path in (source, previous)):
        raise ValueError("입력과 출력 경로는 달라야 합니다.")
    data = report(source, previous)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        with pending.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, ensure_ascii=False, allow_nan=False, indent=2)
            stream.write("\n")
        pending.replace(target)
    return data["summary"]


def main():
    parser = argparse.ArgumentParser(description="기존 핵심 권고의 Spring 수정판 근거 대조 (오프라인)", allow_abbrev=False)
    parser.add_argument("--input", type=Path, required=True, help="tools.sync 정규화 JSON")
    parser.add_argument("--previous", type=Path, help="이전 tools.sync 정규화 JSON")
    parser.add_argument("--output", type=Path, default=sync.BUILD / "advisory-evidence.json")
    args = parser.parse_args()
    try:
        totals = generate(args.input, args.output, args.previous)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"권고 근거 대조 실패: {exc}\n")
    print(f"핵심 권고 {sum(totals.values())}건 · 일치 {totals['same']} · 차이 {totals['changed']} · "
          f"근거 제한 {totals['limited']} · 목록 누락 {totals['missing']} → {args.output}")


if __name__ == "__main__":
    main()
