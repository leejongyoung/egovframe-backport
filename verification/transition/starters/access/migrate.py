"""임시 access 사본의 JDBC 자동설정 참조만 Boot 4 경로로 옮긴다."""

from pathlib import Path


def migrate(module: Path) -> None:
    source = module / 'src/main/java/org/egovframe/boot/access/EgovAccessConfiguration.java'
    data = source.read_bytes()
    old = b'import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;'
    new = b'import org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration;'
    order = b'@AutoConfiguration(after = DataSourceAutoConfiguration.class)'
    if data.count(old) != 1 or new in data or data.count(order) != 1:
        raise ValueError('access: Beta-2 JDBC 자동설정 참조 또는 순서가 다릅니다.')
    source.write_bytes(data.replace(old, new))
