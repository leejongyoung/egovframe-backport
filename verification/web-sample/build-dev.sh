#!/usr/bin/env bash
# 저장소 루트에서 실행한다. 검사를 마친 WAR 경로만 표준 출력으로 보낸다.
set -euo pipefail

run=$(python3 -m tools.web_sample --dev --fetch)
app="$run/dev-5.1.0"
war="$app/target/egovframe-web-sample-5.1.0.war"
settings="$PWD/verification/web-sample/settings.xml"
(
  cd "$app"
  mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$run/maven" \
    -DfailIfNoTests=true -f pom.xml clean package
  unzip -tq "$war"
) >&2
python3 -m tools.web_compatibility "$app" --repository "$run/maven" >&2
printf '%s\n' "$war"
