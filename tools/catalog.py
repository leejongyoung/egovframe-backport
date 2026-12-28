"""Cross-check the published eGovFrame history and the independent review lists offline."""

import argparse
import csv
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINES = {"4.3.2": "43", "5.1.0-Beta-2": "51"}
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
CORE = {"Spring Framework", "Spring Security", "Spring Integration"}
CANDIDATE = "기존 BOM 백포팅 후보"
RECHECK = "이전 권고: 반영 여부 확인"
LISTED = "공식 조치 목록에 포함"
OUTSIDE = "권고 버전 범위 밖"
UNKNOWN = {"개별 사용 버전 확인", "기준선 미선정"}
EXCLUDED = UNKNOWN | {OUTSIDE}
OTHER = {
    "선택 모듈·의존성 확인", "Boot 별도 검토", "Boot 빌드 도구 확인",
    "LDAP Core 별도 검토", "LDAP 테스트·부가 모듈 확인", "기존 개별 패치 검토", "별도 모듈 패치 검토",
}
NOTICE = date(2026, 11, 17)
# Published batch sizes, not counts of deployments or exploitable vulnerabilities.
STAGES = ("egov.1", "egov.2", "dependency")
NOTICE_COUNTS = {"4.3.2": (15, 41, 1), "5.1.0-Beta-2": (8, 31, 1)}
BULLETINS = {"2026-11-19": 90, "2026-12-17": 58}
ADVISORY_FIELDS = "cve published project severity title advisory review notes artifacts oss_fixes".split()
LINE_FIELDS = "decision version modules range fixes source".split()
ADVISORY_FIELDS += [f"{key}_{suffix}" for suffix in LINES.values() for key in LINE_FIELDS]
OPTIONAL = {"notes", "oss_fixes"} | {
    f"{key}_{suffix}" for suffix in LINES.values() for key in ("version", "modules", "range", "fixes")
}


def require(condition, where, problem):
    if not condition:
        raise ValueError(f"{where}: {problem}")


def table(root, name, columns):
    with (root / name).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        require(reader.fieldnames == columns, name, "CSV 헤더 불일치")
        for row in reader:
            at = f"{name}:{reader.line_num}"
            require(None not in row and None not in row.values(), at, "열 개수 불일치")
            for field, text in row.items():
                require(text == text.strip() and (text or field in OPTIONAL), at, f"빈 값 또는 공백: {field}")
            if "line" in row:
                require(row["line"] in LINES, at, "알 수 없는 실행환경")
            if "cve" in row:
                require(re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}", row["cve"]), at, "CVE 형식 오류")
                require(row["severity"] in SEVERITIES, at, "등급 오류")
            yield at, row
        require(reader.line_num > 1, name, "데이터 없음")


def compatibility(root):
    versions = {}
    fields = "line tag java namespace project version source".split()
    for at, row in table(root, "compatibility/runtime.csv", fields):
        line, project = row["line"], row["project"]
        require((line, project) not in versions, at, "실행환경·제품 중복")
        target = ("v4.3.2-Final", "8", "javax") if line == "4.3.2" else ("v5.1.0-Beta-2", "17", "jakarta")
        require((row["tag"], row["java"], row["namespace"]) == target, at, "태그·Java·Servlet 계열 불일치")
        require(row["source"].startswith("https://"), at, "버전 출처 오류")
        versions[line, project] = row["version"]

    modules = {}
    for at, row in table(root, "compatibility/bom.csv", "line project artifact version bom".split()):
        line, project, artifact = row["line"], row["project"], row["artifact"]
        require(project in CORE and versions.get((line, project)) == row["version"], at, "BOM 버전 불일치")
        require(re.fullmatch(r"[\w.-]+:[\w.-]+", artifact), at, "Maven 좌표 오류")
        require((line, artifact) not in modules, at, "BOM 모듈 중복")
        require(row["bom"].startswith("https://maven.egovframe.go.kr/maven/") and
                row["bom"].endswith(f"-{row['version']}.pom"), at, "BOM 출처 오류")
        modules[line, artifact] = project
    return versions, modules


def official_history(root, versions):
    history = {}
    counts = Counter()
    for at, row in table(root, "history/official.csv", "line stage project cve severity".split()):
        line, cve, stage = row["line"], row["cve"], row["stage"]
        require((line, cve) not in history, at, "동일 실행환경의 조치 중복")
        require((line, row["project"]) in versions, at, "실행환경에 없는 제품")
        require(stage in STAGES and (stage == "dependency") == (row["project"] == "Jackson"),
                at, "백포팅 차수 또는 의존성 변경 분류 오류")
        history[line, cve] = row["project"]
        counts[line, stage] += 1
    for line, expected in NOTICE_COUNTS.items():
        require(tuple(counts[line, stage] for stage in STAGES) == expected,
                "history/official.csv", f"{line} 공지 차수별 건수 불일치")
    return history, counts


def check_line(at, row, line, prior, versions, modules, history):
    suffix = LINES[line]
    decision, version, coords, interval, fixes, source = (row[f"{key}_{suffix}"] for key in LINE_FIELDS)
    project = row["project"]
    listed = history.get((line, row["cve"]))
    require(source.startswith("https://"), at, f"{line} 출처 오류")
    require((listed is not None) == (decision == LISTED) and (not listed or listed == project),
            at, f"{line} 공식 조치 기록 불일치")
    if project in CORE:
        require(version == versions.get((line, project)), at, f"{line} 핵심 BOM 기준 버전 불일치")
    require(bool(version) == (decision not in UNKNOWN), at, f"{line} 기준 버전 누락 또는 오기")
    if decision in EXCLUDED:
        require(not (coords or interval or fixes), at, f"{line} 비대상 판정과 대조 근거 충돌")
        return
    require(coords and interval and fixes, at, f"{line} 모듈·범위·수정판 근거 누락")
    if prior:
        require(decision in (RECHECK, LISTED), at, f"{line} 이전 권고 분류 오류")
    elif project in CORE:
        require(decision == CANDIDATE, at, f"{line} 핵심 후보 분류 오류")
    else:
        require(decision in OTHER, at, f"{line} 별도 검토 분류 오류")
    if project in CORE:
        for artifact in coords.split(", "):
            require(modules.get((line, artifact)) == project, at, f"{line} BOM에 없는 모듈: {artifact}")


def load(root=ROOT):
    versions, modules = compatibility(root)
    history, counts = official_history(root, versions)
    seen = set()
    current, previous = [], []
    for name, records in (("egov.3", current), ("prior", previous)):
        prior = name == "prior"
        for at, row in table(root, f"advisories/{name}.csv", ADVISORY_FIELDS):
            cve = row["cve"]
            require(cve not in seen, at, f"권고 중복: {cve}")
            seen.add(cve)
            require(row["advisory"] == f"https://spring.io/security/{cve.lower()}/", at, "공식 권고 URL 불일치")
            require((date.fromisoformat(row["published"]) <= NOTICE) == prior, at, "공지 기준일과 권고 구분 불일치")
            for line in LINES:
                check_line(at, row, line, prior, versions, modules, history)
            if prior:
                require(any(row[f"decision_{s}"] == RECHECK for s in LINES.values()), at, "재검토 계열 없음")
            records.append(row)
    require(Counter(r["published"] for r in current) == BULLETINS,
            "advisories/egov.3.csv", "Spring 공개일별 공지 건수 불일치")
    return counts, current, previous


def select(rows, scope, line=None, severity=None):
    suffixes = [LINES[line]] if line else LINES.values()
    for row in rows:
        if severity and row["severity"] != severity:
            continue
        if scope == "core" and not any(row[f"decision_{s}"] == CANDIDATE for s in suffixes):
            continue
        if scope == "prior" and not any(row[f"decision_{s}"] == RECHECK for s in suffixes):
            continue
        if scope == "current" and line and row[f"decision_{LINES[line]}"] in EXCLUDED:
            continue
        yield row


def main():
    parser = argparse.ArgumentParser(description="eGovFrame 공개 조치 이력과 독립 검토 목록 (오프라인)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="CSV 및 계열별 출처·판정 일관성 검사")
    commands.add_parser("summary", help="조치 이력과 후보 건수 요약")
    listing = commands.add_parser("list", help="선택한 권고를 TSV로 출력")
    listing.add_argument("--scope", choices=("core", "current", "prior"), default="core")
    listing.add_argument("--line", choices=LINES, help="지정 계열에서 검토할 항목만 출력")
    listing.add_argument("--severity", type=str.upper, choices=SEVERITIES)
    args = parser.parse_args()
    try:
        counts, current, previous = load()
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"검증 실패: {exc}\n")
    if args.command == "check":
        print(f"검증 통과: 공식 조치 {sum(counts.values())}행 / 신규 권고 {len(current)}건 / 이전 검토 {len(previous)}건")
    elif args.command == "summary":
        print("실행환경", *STAGES, "핵심 후보", "이전 재검토", sep="\t")
        for line in LINES:
            print(line, *(counts[line, s] for s in STAGES), sum(1 for _ in select(current, "core", line)),
                  sum(1 for _ in select(previous, "prior", line)), sep="\t")
        distinct = Counter(r["severity"] for r in select(current, "core"))
        print(f"신규 {len(current)}건 중 핵심 후보 {sum(distinct.values())}건 (계열 중복 제외):",
              ", ".join(f"{s} {distinct[s]}" for s in SEVERITIES))
        print(f"이전 검토 {len(previous)}건은 별도 집계. 버전 대조는 실제 노출 판정이 아닙니다.")
    else:
        rows = previous if args.scope == "prior" else current
        lines = [args.line] if args.line else LINES
        writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
        writer.writerow(["CVE", "등급", "제품군", *lines, "제목", "공식 권고"])
        for row in select(rows, args.scope, args.line, args.severity):
            decisions = [row[f"decision_{LINES[line]}"] for line in lines]
            writer.writerow([row["cve"], row["severity"], row["project"], *decisions, row["title"], row["advisory"]])


if __name__ == "__main__":
    main()
