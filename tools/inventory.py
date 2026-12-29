"""Read declared POM metadata from a local Maven repository, without resolving parents."""

import argparse
import csv
import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .catalog import ROOT, table

REPOSITORY = "https://maven.egovframe.go.kr/maven/"
NAMESPACE = "http://maven.apache.org/POM/4.0.0"
COLUMNS = "group artifact version status url sha256 license license_url scm".split()


def declarations(raw, gav):
    return project_declarations(ET.fromstring(raw), gav)


def project_declarations(project, gav):
    if project.tag not in ("project", f"{{{NAMESPACE}}}project"):
        raise ValueError("Maven project 아님")
    ns = {"": NAMESPACE} if project.tag != "project" else None

    def text(path, element=project):
        return element.findtext(path, "", ns).strip()

    declared = (text("groupId") or text("parent/groupId"), text("artifactId"),
                text("version") or text("parent/version"))
    if declared != gav:
        raise ValueError("POM 좌표 불일치")

    licenses = project.findall("licenses/license", ns)

    def values(field):
        items = [text(field, license_node) for license_node in licenses]
        return ";".join(items) if any(items) else ""

    scm = text("scm/url") or text("scm/connection") or text("scm/developerConnection")
    return values("name"), values("url"), scm


def inventory(coordinates, cache):
    seen = set()
    for at, row in table(coordinates.parent, coordinates.name, [*COLUMNS[:3], "tags"]):
        gav = group, artifact, version = tuple(row[k] for k in COLUMNS[:3])
        if not all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part)
                   for part in (*group.split("."), artifact, version)):
            raise ValueError(f"{at}: Maven 좌표 오류")
        if gav in seen:
            raise ValueError(f"{at}: Maven 좌표 중복")
        seen.add(gav)
        relative = f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}.pom"
        url = REPOSITORY + relative
        try:
            raw = (cache / relative).read_bytes()
            metadata = declarations(raw, gav)
        except (OSError, ET.ParseError, LookupError, ValueError):
            # A local cache miss is not evidence of an HTTP 404 or 410.
            yield (*gav, "unknown", url, "", "", "", "")
        else:
            yield (*gav, "found", url, hashlib.sha256(raw).hexdigest(), *metadata)


def main():
    parser = argparse.ArgumentParser(description="로컬 Maven 캐시에서 POM 근거 CSV 생성")
    parser.add_argument("--cache", type=Path, required=True, help="Maven 저장소 루트")
    parser.add_argument("--coordinates", type=Path, default=ROOT / "artifacts/coordinates.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "build/poms.csv")
    args = parser.parse_args()
    if not args.cache.is_dir():
        parser.error("--cache에 기존 Maven 저장소 디렉터리를 지정하세요.")
    if args.coordinates.resolve() == args.output.resolve():
        parser.error("입력과 출력 경로는 달라야 합니다.")
    try:
        rows = list(inventory(args.coordinates, args.cache))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS)
            writer.writerows(rows)
    except (OSError, csv.Error, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
