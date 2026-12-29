"""Normalize Spring's public security page-data without editing the reviewed catalog."""

import argparse
import json
import re
from datetime import date
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .catalog import ROOT

INDEX = "https://spring.io/page-data/security/page-data.json"
BUILD = ROOT / "build"
MONTHS = "January February March April May June July August September October November December".split()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # urllib raises HTTPError rather than requesting the new URL.


def fetch():
    request = Request(INDEX, headers={
        "Accept": "application/json",
        "User-Agent": "egovframe-backport/1.0 (public advisory index reader)",
    })
    with build_opener(NoRedirect).open(request, timeout=20) as response:
        if response.status != 200:
            raise ValueError(f"Spring 목록 응답: HTTP {response.status}")
        return response.read().decode("utf-8")


def published(value):
    # Spring uses English month names even on hosts with a different LC_TIME.
    match = re.fullmatch(r"([A-Za-z]+) ([0-9]{1,2}), ([0-9]{4})", value)
    if match and match[1] in MONTHS:
        try:
            return date(int(match[3]), MONTHS.index(match[1]) + 1, int(match[2])).isoformat()
        except ValueError:
            pass
    raise ValueError(f"publishedAt 날짜 오류: {value}")


def text(obj, key):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key}: 비어 있지 않은 문자열 필요")
    return value.strip()


def artifacts(obj):
    if "artifacts" not in obj:
        return []
    items = obj["artifacts"]
    if not isinstance(items, list) or not all(isinstance(a, str) and a.strip() for a in items):
        raise ValueError("artifacts: 문자열 배열 필요")
    return items


def affected(raw):
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f"affected JSON 오류: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("versions"), list):
        raise ValueError("affected.versions 배열 필요")
    for i, span in enumerate(data["versions"]):
        if not isinstance(span, dict):
            raise ValueError(f"versions[{i}]: 객체 필요")
        for key in ("introduced", "last-affected"):
            if key in span:
                text(span, key)
        if "artifacts" in span:
            artifacts(span)
        if "fixes" not in span:
            span["fixes"] = []
        if not isinstance(span["fixes"], list):
            raise ValueError(f"versions[{i}].fixes: 배열 필요")
        for fix in span["fixes"]:
            if not isinstance(fix, dict):
                raise ValueError(f"versions[{i}].fixes: 수정판 객체 필요")
            text(fix, "version")
            if "availability" in fix:
                text(fix, "availability")
    return artifacts(data), data["versions"]


def normalize(index):
    try:
        nodes = index["result"]["data"]["cves"]["nodes"]
    except (KeyError, TypeError) as exc:
        raise ValueError("result.data.cves.nodes 경로 오류") from exc
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("result.data.cves.nodes: 비어 있지 않은 배열 필요")

    rows = {}
    for i, node in enumerate(nodes):
        if not isinstance(node, dict) or not isinstance(node.get("fields"), dict):
            raise ValueError(f"nodes[{i}].fields: 객체 필요")
        fields = node["fields"]
        try:
            cve = text(fields, "slug").upper()
            if not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}", cve):
                raise ValueError(f"slug 오류: {cve}")
            modules, versions = affected(text(fields, "affected"))
            row = {
                "cve": cve,
                "published": published(text(fields, "publishedAt")),
                "project": text(fields, "project"),
                "severity": text(fields, "severity").upper(),
                "advisory": f"https://spring.io/security/{cve.lower()}/",
                "artifacts": modules,
                "versions": versions,
            }
        except ValueError as exc:
            raise ValueError(f"nodes[{i}].fields: {exc}") from exc
        if cve in rows and rows[cve] != row:
            raise ValueError(f"nodes[{i}]: {cve} 중복 권고 내용 불일치")
        rows[cve] = row
    return [rows[cve] for cve in sorted(rows)]


def sync(source, output):
    target = output.resolve()
    if not target.is_relative_to(BUILD) or target.suffix != ".json" or output.is_symlink():
        raise ValueError("출력은 저장소 build/ 아래의 .json 파일이어야 합니다.")
    if source is not None and source.resolve() == target:
        raise ValueError("입력과 출력 경로는 달라야 합니다.")
    raw = source.read_text(encoding="utf-8") if source is not None else fetch()
    rows = normalize(json.loads(raw))
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as directory:
        pending = Path(directory) / target.name
        with pending.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(rows, stream, ensure_ascii=False, allow_nan=False, indent=2)
            stream.write("\n")
        pending.replace(target)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description="Spring 공개 권고 목록 정규화", allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="저장한 Spring page-data JSON 파일")
    source.add_argument("--online", action="store_true", help=f"공개 목록 한 건 조회: {INDEX}")
    parser.add_argument("--output", type=Path, default=BUILD / "advisories.json")
    args = parser.parse_args()
    try:
        count = sync(args.input, args.output)
    except (OSError, HTTPException, ValueError) as exc:
        parser.exit(1, f"Spring 권고 동기화 실패: {exc}\n")
    print(f"Spring 공개 권고 {count}건 → {args.output}")


if __name__ == "__main__":
    main()
