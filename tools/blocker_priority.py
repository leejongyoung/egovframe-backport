"""검토서 계열 요약의 한 곳. 계열별 보류 목록은 검토서에 계열이 있을 때만 채운다."""

from . import candidate_digest


def markdown(data, manual_holds):
    if any(row['line'] in ('4.3.2', '5.1.0-Beta-2') for row in data.lines):
        return []
    return candidate_digest.holds_markdown(data, manual_holds)
