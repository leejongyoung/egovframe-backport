"""Boot 4 임시 사본에서 환경 후처리기 인터페이스와 등록 키를 함께 옮긴다."""

from pathlib import Path


def migrate(module: Path) -> None:
    main = module / 'src/main'
    java = main / 'java/org/egovframe/boot/logging/env/EgovLoggingCorrelationEnvironmentPostProcessor.java'
    factories = main / 'resources/META-INF/spring.factories'
    old = b'org.springframework.boot.env.EnvironmentPostProcessor'
    new = b'org.springframework.boot.EnvironmentPostProcessor'
    source = java.read_bytes()
    registration = factories.read_bytes()
    if (source.count(b'import ' + old + b';') != 1 or source.count(old) != 1
            or not registration.startswith(old + b'=') or registration.count(old) != 1
            or new in source or new in registration):
        raise ValueError('logging: Beta-2 환경 후처리기 import 또는 등록 키가 다릅니다.')
    java.write_bytes(source.replace(old, new))
    factories.write_bytes(registration.replace(old, new))
