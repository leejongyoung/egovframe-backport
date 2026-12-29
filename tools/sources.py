"""로컬 Maven 저장소의 sources JAR 메타데이터를 CSV로 출력한다."""

import argparse
import csv
import hashlib
import re
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://maven.egovframe.go.kr/maven/"
HEADER = ("group", "artifact", "version", "status", "url", "sha256", "license_evidence")
SOURCE = (".java", ".kt", ".groovy", ".scala", ".aj")
NOTICE = re.compile(r"(?:licen[sc]e|notice)(?:[._-].*)?", re.IGNORECASE)


def evidence(path):
    """원본을 추출하지 않고 중앙 디렉터리와 로컬 헤더를 확인한다."""
    with path.open("rb") as jar:
        names = []
        has_source = False
        with ZipFile(jar) as archive:
            for entry in archive.infolist():
                with archive.open(entry):  # 로컬 헤더만 읽고 압축 데이터는 읽지 않는다.
                    name = entry.filename
                    if entry.file_size and name.lower().endswith(SOURCE):
                        has_source = True
                    if NOTICE.fullmatch(name.rsplit("/", 1)[-1]):
                        names.append(name)
        if not has_source:
            raise BadZipFile("지원하는 소스 파일 항목 없음")
        jar.seek(0)
        return hashlib.file_digest(jar, "sha256").hexdigest(), ";".join(sorted(names))


def audit(repository, group, artifact, version):
    if artifact.endswith("-bom"):
        return "not-applicable", "", "", ""
    relative = f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}-sources.jar"
    url = BASE + relative
    try:
        digest, names = evidence(repository / relative)
    except FileNotFoundError:
        # 로컬 캐시 누락은 공식 저장소의 404 또는 410 응답이 아니다.
        return "unknown", url, "", ""
    except (OSError, BadZipFile, RuntimeError, UnicodeDecodeError, EOFError) as exc:
        print(f"{group}:{artifact}:{version}: {exc}", file=sys.stderr)
        return "unknown", url, "", ""
    return "found", url, digest, names


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True, help="로컬 Maven 저장소 루트")
    args = parser.parse_args()
    if not args.repository.is_dir():
        parser.error("로컬 Maven 저장소 디렉터리를 지정하세요.")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(HEADER)
    with (ROOT / "artifacts/coordinates.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            gav = row["group"], row["artifact"], row["version"]
            writer.writerow((*gav, *audit(args.repository, *gav)))


if __name__ == "__main__":
    main()
