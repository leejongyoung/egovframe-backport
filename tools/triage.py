"""Prepare a per-release review queue from normalized public advisories, offline."""

import argparse
import csv
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from . import catalog
from .sync import BUILD, artifacts, text


FIELDS = ("cve published line project severity version ranges modules bom_modules match "
          "official_project reviewed comparison queue action advisory").split()
ACTIONS = {
    "listed": "해당 계열 공식 조치 이력 참조",
    "prior": "이전 공지·반영 근거 재확인",
    "changed": "권고 원문과 기존 판정 재대조",
    "core": "BOM 모듈·사용 조건·기존 백포팅 확인",
    "optional": "별도·선택 모듈 및 사용 조건 확인",
    "unmapped": "계열별 버전·모듈 근거 확보",
    "unknown": "권고 원문에서 버전 경계 확인",
    "outside": "기준 버전만 범위 밖, 버전 재정의 확인",
}


def iso_date(value):
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("YYYY-MM-DD 필요")
    return day


def disclosures(records, since):
    if not isinstance(records, list):
        raise ValueError("정규화한 권고 배열 필요")
    unique = {}
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("권고 객체 필요")
        cve = text(row, "cve")
        if not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}", cve) or row["cve"] != cve:
            raise ValueError("CVE 형식 오류")
        if row.get("advisory") != f"https://spring.io/security/{cve.lower()}/":
            raise ValueError(f"{cve}: 공식 원문 주소 불일치")
        for field in ("published", "project", "severity"):
            value = text(row, field)
            if row[field] != value or not value.isprintable() or not value[0].isalnum():
                raise ValueError(f"{cve}: {field} 형식 오류")
        iso_date(row["published"])
        if not isinstance(row.get("versions"), list):
            raise ValueError(f"{cve}: 버전 배열 필요")
        for entry in (row, *row["versions"]):
            if not isinstance(entry, dict) or any(
                not re.fullmatch(r"[\w][\w.-]*:[\w][\w.-]*", a) for a in artifacts(entry)
            ):
                raise ValueError(f"{cve}: 모듈 좌표 오류")
        if cve in unique and unique[cve] != row:
            raise ValueError(f"{cve}: 중복 권고 내용 불일치")
        unique[cve] = row
    cutoff = since.isoformat()
    return sorted((r for r in unique.values() if r["published"] >= cutoff),
                  key=lambda r: (r["published"], r["cve"]))


def number(value):
    """Only Spring numeric releases, including legacy and eGovFrame suffixes."""
    if isinstance(value, str):
        match = re.fullmatch(r"([0-9]+(?:\.[0-9]+){2,3})(?:\.RELEASE|-egov\.[0-9]+)?", value)
        if match:
            parts = tuple(map(int, match[1].split(".")))
            return parts if len(parts) == 4 else (*parts, 0)
    return None


def compare(row, line, version, bom):
    if not version:
        return "unmapped", "", "", ""
    target = number(version)
    intervals, modules = set(), set()
    uncertain = target is None or not row["versions"]
    for span in row["versions"]:
        lower = number(span["introduced"]) if "introduced" in span else (0, 0, 0, 0)
        upper = number(span.get("last-affected"))
        if lower is None or upper is None or lower > upper:
            uncertain = True
        elif target is not None and lower <= target <= upper:
            intervals.add(f"{span.get('introduced', '이전')} ~ {span['last-affected']}")
            modules.update(span.get("artifacts", row.get("artifacts", [])))
    managed = {a for a in modules if bom.get((line, a)) == row["project"]}
    if uncertain:
        match = "unknown"
    elif not intervals:
        match = "outside"
    elif managed:
        match = "core"
    elif not modules or row["project"] in catalog.CORE:
        match = "unmapped"
    else:
        match = "optional"
    return match, "; ".join(sorted(intervals)), ", ".join(sorted(modules)), ", ".join(sorted(managed))


def cross_check(row, review, suffix, match, version, ranges, modules):
    if not review:
        return "new"
    if any(row[key] != review[key] for key in ("published", "project", "severity")):
        return "changed"
    if not version or match == "unknown":
        return "limited"
    decision = review[f"decision_{suffix}"]
    expected = review[f"modules_{suffix}"]
    if (number(version) != number(review[f"version_{suffix}"])
            or ranges != review[f"range_{suffix}"]
            or modules != ", ".join(sorted(expected.split(", ")))
            or (decision == catalog.OUTSIDE) != (match == "outside")
            or (decision == catalog.CANDIDATE and match != "core")):
        return "changed"
    return "same"


def review_rows(records, since=date.min):
    versions, bom = catalog.compatibility(catalog.ROOT)
    history, _ = catalog.official_history(catalog.ROOT, versions)
    reviews = {}
    for name in ("egov.3", "prior"):
        for at, review in catalog.table(catalog.ROOT, f"advisories/{name}.csv", catalog.ADVISORY_FIELDS):
            catalog.require(review["cve"] not in reviews, at, "권고 중복")
            for line in catalog.LINES:
                catalog.check_line(at, review, line, name == "prior", versions, bom, history)
            reviews[review["cve"]] = review

    for row in disclosures(records, since):
        cve = row["cve"]
        review = reviews.get(cve)
        for line, suffix in catalog.LINES.items():
            version = versions.get((line, row["project"]), "")
            match, ranges, modules, managed = compare(row, line, version, bom)
            official = history.get((line, cve), "")
            decision = review[f"decision_{suffix}"] if review else ""
            check = cross_check(row, review, suffix, match, version, ranges, modules)
            if official:
                queue = "listed"
                if official != row["project"]:
                    check = "changed"
            elif decision == catalog.RECHECK:
                queue = "prior"
            elif check == "changed":
                queue = "changed"
            elif row["published"] <= catalog.NOTICE.isoformat() and match in ("core", "optional"):
                queue = "prior"
            else:
                queue = match
            yield {
                "cve": cve, "published": row["published"], "line": line, "project": row["project"],
                "severity": row["severity"], "advisory": row["advisory"], "version": version,
                "ranges": ranges, "modules": modules, "bom_modules": managed, "match": match,
                "official_project": official, "reviewed": decision, "comparison": check,
                "queue": queue, "action": ACTIONS["changed" if check == "changed" else queue],
            }


def triage(source, output, since):
    target = output.resolve()
    if not target.is_relative_to(BUILD) or target.suffix != ".csv" or output.is_symlink():
        raise ValueError("출력은 저장소 build/ 아래의 .csv 파일이어야 합니다.")
    if source.resolve() == target:
        raise ValueError("입력과 출력 경로는 달라야 합니다.")
    records = json.loads(source.read_text(encoding="utf-8"))
    target.parent.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    changed = 0
    core = {line: set() for line in catalog.LINES}
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        with pending.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            for row in review_rows(records, since):
                writer.writerow(row)
                counts[row["queue"]] += 1
                changed += row["comparison"] == "changed"
                if row["queue"] == "core":
                    core[row["line"]].add(row["cve"])
        pending.replace(target)
    lines = " · ".join(f"{line} {len(ids)}건" for line, ids in core.items())
    print(f"공개 권고 {counts.total() // len(core)}건 · 계열별 {counts.total()}행 · "
          f"핵심 후보 고유 {len(set.union(*core.values()))}건 "
          f"(공통 {len(set.intersection(*core.values()))}건 · {lines}) · "
          f"공식 이력 {counts['listed']}행 · 이전 검토 {counts['prior']}행 · 근거 차이 {changed}행")


def main():
    parser = argparse.ArgumentParser(description="공개 권고와 실행환경별 기존 근거 대조 (오프라인)", allow_abbrev=False)
    parser.add_argument("--input", required=True, type=Path, help="tools.sync가 정규화한 JSON")
    parser.add_argument("--since", type=iso_date, default=date.min, help="공개일 하한 포함 (YYYY-MM-DD)")
    parser.add_argument("--output", type=Path, default=BUILD / "review.csv")
    args = parser.parse_args()
    try:
        triage(args.input, args.output, args.since)
    except (ValueError, OSError, csv.Error) as exc:
        parser.exit(1, f"권고 대조 실패: {exc}\n")


if __name__ == "__main__":
    main()
