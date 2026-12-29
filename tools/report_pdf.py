"""검증된 검토 목록을 로컬 Chrome 또는 Chromium으로 PDF에 인쇄한다."""

import argparse
import csv
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import catalog, report


BROWSERS = (
    'google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
)


def find_chrome(path=None):
    for name in (path,) if path else BROWSERS:
        if executable := shutil.which(name):
            return executable
    raise ValueError('Chrome 또는 Chromium 실행 파일을 --chrome으로 지정하세요')


def publish_pdf(source, output):
    with source.open('rb') as stream:
        header = stream.read(5)
        stream.seek(max(0, source.stat().st_size - 64))
        if header != b'%PDF-' or not stream.read().rstrip().endswith(b'%%EOF'):
            raise ValueError('브라우저가 완전한 PDF를 만들지 못했습니다')
    source.replace(output)


def render_pdf(output, write_page, chrome=None):
    if output.suffix.lower() != '.pdf':
        raise ValueError('출력 파일 확장자는 .pdf여야 합니다')
    executable = find_chrome(chrome)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        root = Path(folder).absolute()
        page, pdf = root / 'index.html', root / 'report.pdf'
        write_page(page)
        try:
            subprocess.run([
                executable, '--headless', f'--user-data-dir={root / "profile"}',
                '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
                '--disable-component-update', '--disable-sync', '--host-resolver-rules=MAP * ~NOTFOUND',
                '--no-pdf-header-footer', f'--print-to-pdf={pdf}', page.as_uri(),
            ], check=True, timeout=90, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as exc:
            raise ValueError('브라우저 인쇄 시간이 90초를 넘었습니다') from exc
        except subprocess.CalledProcessError as exc:
            raise ValueError(f'브라우저 종료 코드 {exc.returncode}') from exc
        publish_pdf(pdf, output)


def export(output, chrome=None, **filters):
    def write_page(page):
        report.write_dashboard(page, report.load_data(), **filters)

    render_pdf(output, write_page, chrome)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='PDF 파일 경로')
    parser.add_argument('--chrome', help='Chrome 또는 Chromium 실행 파일 경로')
    parser.add_argument('--scope', choices=report.SCOPES, default='all', help='검토 구분')
    parser.add_argument('--line', choices=catalog.LINES, help='실행환경')
    parser.add_argument('--severity', choices=catalog.SEVERITIES, help='Spring 등급')
    parser.add_argument('--status', choices=report.STATUSES, help='핵심 후보 검토 상태')
    parser.add_argument('--search', default='', help='목록과 상세 근거에서 찾을 문자열')
    args = parser.parse_args()
    try:
        export(**vars(args))
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f'PDF 생성 실패: {exc}\n')
    print(f'검토 PDF 저장: {args.output}')


if __name__ == '__main__':
    main()
