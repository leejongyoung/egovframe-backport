#!/usr/bin/env bash
# 4.3.0 예제에 4.3.2 파생 POM을 적용한다. 검사한 WAR 경로만 표준 출력으로 보낸다.
set -euo pipefail

run=$(python3 -m tools.web43 --fetch)
app="$run/v4.3.0"
war="$app/target/web-example-1.0.0.war"
settings="$PWD/verification/web-sample/settings.xml"
(
  cd "$app"
  mvn -B -ntp -s "$settings" -gs "$run/settings.xml" -Dmaven.repo.local="$run/maven" \
    -DfailIfNoTests=true -DreuseForks=false -f pom-4.3.2.xml clean package
  unzip -tq "$war"
) >&2
python3 -m tools.web43 --check "$run" >&2
printf '%s\n' "$war"
