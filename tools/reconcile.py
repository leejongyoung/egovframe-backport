"""Compare the November notice and FAQ listings without changing either source."""

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from tools.catalog import LINES, NOTICE_COUNTS, ROOT, SEVERITIES, STAGES, require, table

FIELDS = "line stage project cve severity".split()
FAQ_STAGES = ("egov.2", "dependency")
RELEASE = re.compile(r"■ 실행환경 v(5\.1\.0 \(beta 2\)|4\.3\.2) 적용 방법", re.I)
ITEM = re.compile(r"- ([A-Za-z0-9 .+-]+) (CVE-[0-9]{4}-[0-9]{4,}) ?\(([A-Za-z]+)\)")


class Detail(NamedTuple):
    stage: str
    project: str
    severity: str

    def __str__(self):
        return f"{self.stage} / {self.project} / {self.severity}"


REVIEWED = ("5.1.0-Beta-2", "CVE-2026-40984")
MICROMETER = Detail("egov.2", "Micrometer", "HIGH")


def add(rows, at, line, stage, project, cve, severity):
    key = line, cve
    require(key not in rows, at, f"{line} {cve} 중복")
    require(stage in STAGES, at, f"{line} {cve} 차수 오류")
    require(severity in SEVERITIES, at, f"{line} {cve} 등급 오류")
    rows[key] = Detail(stage, project, severity)


def load_csv(name):
    rows = {}
    for at, row in table(ROOT, name, FIELDS):
        add(rows, at, **row)
    return rows


def parse_faq(stream):
    rows, declared = {}, {}
    line = stage = None
    for number, raw in enumerate(stream, 1):
        # Descriptions can mention other CVEs. Only a list item's heading is evidence.
        text = " ".join(raw.partition(":")[0].split())
        at = f"FAQ:{number}"
        if text.startswith("■"):
            line = stage = None
            if match := RELEASE.match(text):
                line = "4.3.2" if match[1] == "4.3.2" else "5.1.0-Beta-2"
        elif text.startswith("*") and "취약점" in text:
            require(line, at, "실행환경 제목 누락 또는 미지원 형식")
            if "-egov.2 적용" in text:
                stage = "egov.2"
            elif "의존 라이브러리 버전 변경" in text:
                stage = "dependency"
            else:
                raise ValueError(f"{at}: 확인되지 않은 조치 차수")
            count = re.search(r"([0-9]+)건\)$", text)
            require(count, at, f"{line} {stage} 표기 건수 누락")
            require((line, stage) not in declared, at, f"{line} {stage} 목록 중복")
            declared[line, stage] = int(count[1])
        elif (text.startswith("-") and (stage or "CVE-" in text)) or (stage and "CVE-" in text):
            require(stage, at, "조치 목록 밖의 CVE 항목")
            item = ITEM.fullmatch(text)
            require(item, at, f"{line} {stage} 항목 형식 오류")
            add(rows, at, line, stage, item[1], item[2], item[3].upper())
    require(rows, "FAQ", "상세 목록 없음")
    return rows, declared


def compare(notice, faq, declared=None):
    counts = Counter((line, detail.stage) for (line, _), detail in notice.items())
    current = {key: row for key, row in notice.items() if row.stage in FAQ_STAGES}
    faq_counts = Counter((line, detail.stage) for (line, _), detail in faq.items())
    issues = []
    print(f"공지 {len(notice)}행 (이전 egov.1 {len(notice) - len(current)}행 제외) | "
          f"대조 대상: 공지 {len(current)}행 / FAQ {len(faq)}행")
    for line in LINES:
        if tuple(counts[line, stage] for stage in STAGES) != NOTICE_COUNTS[line]:
            issues.append(f"{line} 공지 차수별 건수 변경")
        for stage in FAQ_STAGES:
            key = line, stage
            print(f"{line} {stage}: 공지 {counts[key]} / FAQ {faq_counts[key]}")
            if declared is not None and declared.get(key) != faq_counts[key]:
                issues.append(f"{line} {stage} FAQ 표기 {declared.get(key, '없음')} / 목록 {faq_counts[key]}")

    for key in sorted(current.keys() | faq.keys()):
        left, right = current.get(key), faq.get(key)
        label = " ".join(key)
        if key == REVIEWED and left is None and right == MICROMETER:
            print(f"[검토됨] FAQ에만 있음: {label} {right}")
        elif left != right:
            issues.append(f"{label} 공지: {left or '없음'} | FAQ: {right or '없음'}")
    if REVIEWED in notice or faq.get(REVIEWED) != MICROMETER:
        issues.append(f"{' '.join(REVIEWED)} 검토한 FAQ 단독 항목 변경")
    shared = "4.3.2", REVIEWED[1]
    if current.get(shared) == faq.get(shared) == MICROMETER:
        print(f"[일치] {' '.join(shared)} {MICROMETER}")
    elif current.get(shared) == faq.get(shared):
        issues.append(f"{' '.join(shared)} 공통 Micrometer 항목 변경")
    for issue in issues:
        print(f"[재검토] {issue}")
    return issues


def main(argv=None):
    parser = argparse.ArgumentParser(description="실행환경별 공지와 FAQ의 11월 추가 조치 대조 (오프라인)")
    parser.add_argument("--input", type=Path, help="history/faq.csv 대신 읽을 FAQ 본문 텍스트 (UTF-8)")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="검토한 차이와 다르면 종료 코드 1")
    modes.add_argument("--emit-csv", action="store_true", help="대조 대신 정규화한 FAQ CSV를 표준 출력으로 내보내기")
    args = parser.parse_args(argv)
    try:
        declared = None
        if args.input:
            with args.input.open(encoding="utf-8-sig") as stream:
                faq, declared = parse_faq(stream)
        else:
            faq = load_csv("history/faq.csv")
        if args.emit_csv:
            writer = csv.writer(sys.stdout, lineterminator="\n")
            writer.writerow(FIELDS)
            for (line, cve), row in faq.items():
                writer.writerow((line, row.stage, row.project, cve, row.severity))
            return 0
        issues = compare(load_csv("history/official.csv"), faq, declared)
        return 1 if args.check and issues else 0
    except (OSError, csv.Error, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
