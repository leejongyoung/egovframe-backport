"""Locate runnable JDKs for the verification matrix without invoking version managers."""

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MATRIX = Path(__file__).resolve().parents[1] / "verification" / "jdks.csv"
HOME_VAR = re.compile(r"(?:JAVA|JDK)(?:_?\d+)?_HOME(?:_\d+)?(?:_X64|_ARM64|_X86)?")
JAVA = re.compile(r'^(?:openjdk|java) version "([^"\s]+)"', re.MULTILINE)
JAVAC = re.compile(r"^javac (\S+)", re.MULTILINE)


def candidates():
    for name in sorted(os.environ, key=lambda key: (key != "JAVA_HOME", key)):
        if HOME_VAR.fullmatch(name) and os.environ[name]:
            yield Path(os.environ[name])

    data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    mise = Path(os.environ.get("MISE_DATA_DIR", data / "mise"))
    installs = Path(os.environ.get("MISE_INSTALLS_DIR", mise / "installs"))
    for root in (installs / "java", Path("/usr/lib/jvm"), Path("/Library/Java/JavaVirtualMachines"),
                 Path.home() / "Library/Java/JavaVirtualMachines"):
        yield from sorted(root.glob("*"))

    # Do not run PATH shims (including macOS's JDK installer prompt).
    javac = shutil.which("javac")
    if javac:
        home = Path(javac).resolve().parent.parent
        if (home / "release").is_file():
            yield home


def version(binary, pattern):
    try:
        result = subprocess.run([binary, "-version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", timeout=5, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    match = pattern.search(result.stdout)
    return match[1] if match else None


def major(version):
    match = re.match(r"(?:1\.)?(\d+)", version or "")
    return int(match[1]) if match else None


def discover(majors):
    seen = set()
    suffix = ".exe" if os.name == "nt" else ""
    for path in candidates():
        try:
            home = path.resolve(strict=True)
            if (home / "Contents/Home").is_dir():
                home = (home / "Contents/Home").resolve(strict=True)
        except (OSError, RuntimeError):  # Broken or looping installation aliases.
            continue
        if home in seen:
            continue
        seen.add(home)
        java = home / "bin" / ("java" + suffix)
        javac = home / "bin" / ("javac" + suffix)
        if not java.is_file() or not javac.is_file():
            continue
        runtime = version(java, JAVA)
        number = major(runtime)
        if number in majors and major(version(javac, JAVAC)) == number:
            yield number, runtime, home


def main():
    with MATRIX.open(encoding="utf-8", newline="") as source:
        majors = sorted({int(row["test_jdk"]) for row in csv.DictReader(source)})
    parser = argparse.ArgumentParser(description="검증 표에 있는 로컬 JDK의 실행 가능 여부를 확인합니다.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--require", type=int, choices=majors, nargs="+", action="extend", default=[],
                      help="지정한 JDK 중 하나라도 없으면 종료 코드 1")
    mode.add_argument("--home", type=int, choices=majors, help="해당 JDK의 첫 번째 실제 홈 경로만 출력")
    args = parser.parse_args()

    if args.home:
        for _, _, home in discover({args.home}):
            print(home)
            return 0
        print(f"JDK {args.home}을(를) 찾지 못했습니다.", file=sys.stderr)
        return 1

    found = {number: [] for number in majors}
    for number, runtime, home in discover(majors):
        found[number].append((runtime, home))
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(("JDK", "상태", "java 버전", "JAVA_HOME"))
    for number, installations in found.items():
        if not installations:
            writer.writerow((number, "미확인", "", ""))
        for runtime, home in installations:
            writer.writerow((number, "발견", runtime, home))
    return int(any(not found[number] for number in args.require))


if __name__ == "__main__":
    sys.exit(main())
