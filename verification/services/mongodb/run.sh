#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../../.."
work="$PWD/build/phase9/21"
settings="$PWD/verification/web-sample/settings.xml"
repo=${EGOV_MAVEN_REPO:-"$work/repo"}
mkdir -p "$work" "$repo"
repo=$(cd "$repo" && pwd)
run=$(mktemp -d "$work/run.XXXXXXXX")
project="$run/mongodb"
mkdir -p "$project/src/main/java"
cp verification/services/mongodb/pom.xml "$project/"
cp -R verification/services/mongodb/src/test "$project/src/"

copy_source() {
  if [[ -n ${EGOV_RUNTIME_GIT:-} ]]; then
    git -C "$EGOV_RUNTIME_GIT" show "617153f5854ed707b93a3783f2b95743035460b1:$1" >"$2"
  else
    cp "build/phase8/05/source51/$1" "$2"
  fi
}
copy_source pom.xml "$run/pom.xml"
copy_source Persistence/org.egovframe.rte.psl.data.mongodb/src/main/java/org/egovframe/rte/psl/data/mongodb/repository/EgovMongoDbRepository.java \
  "$project/src/main/java/EgovMongoDbRepository.java"
copy_source Persistence/org.egovframe.rte.psl.reactive.mongodb/src/main/java/org/egovframe/rte/psl/reactive/mongodb/repository/EgovReactiveMongoDbRepository.java \
  "$project/src/main/java/EgovReactiveMongoDbRepository.java"
cd "$run"
shasum -a 256 -c - <<'HASHES'
f687c2a674d0436f02fe762e0d9034251d6c7894a0bd7d96870a78b0c78bc907  pom.xml
88490361e972cd0324ff55473d28d40ef23777319499339834605c9aea6da2e8  mongodb/src/main/java/EgovMongoDbRepository.java
e97df3b2f8dda6d126c5c21909028c75c05dca8e0c5bc36366d75c5a2c7f4704  mongodb/src/main/java/EgovReactiveMongoDbRepository.java
HASHES

cleanup() {
  if [[ -s mongodb.cid ]]; then
    docker rm -fv "$(<mongodb.cid)" >/dev/null
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cid=$(docker create --cidfile mongodb.cid --pull=never -p 127.0.0.1::27017 mongo:7)
docker start "$cid" >/dev/null
address=$(docker port "$cid" 27017/tcp)
[[ $address =~ ^127\.0\.0\.1:[0-9]+$ ]]
export MONGODB_TEST_PORT=${address##*:}

mvn -B -ntp -s "$settings" -gs "$settings" -Dmaven.repo.local="$repo" \
  -f mongodb/pom.xml -Dtest=MongoServiceTest test
report=mongodb/target/surefire-reports/TEST-org.egovframe.backport.MongoServiceTest.xml
python3 - "$report" <<'PY'
import sys
import xml.etree.ElementTree as ET

suite = ET.parse(sys.argv[1]).getroot()
expected = {'syncCrud', 'reactiveCrud', 'syncDuplicate', 'reactiveDuplicate'}
cases = suite.findall('testcase')
if (len(cases) != len(expected) or {case.get('name') for case in cases} != expected
        or any(suite.get(key) != '0' for key in ('errors', 'failures', 'skipped'))):
    sys.exit('MongoDB 연동 시험 4건의 통과 근거를 확인할 수 없습니다.')
PY

docker exec "$cid" mongosh --quiet --eval '
  const rows = db.getSiblingDB("verification").entries.find({}, {_id: 1, title: 1}).sort({_id: 1}).toArray();
  print("MongoDB " + db.version() + " · " + JSON.stringify(rows));
  if (!db.version().startsWith("7.") || rows.length !== 2 ||
      rows[0]._id !== 3 || rows[0].title !== "동기 원본" ||
      rows[1]._id !== 4 || rows[1].title !== "리액티브 원본") quit(1);
'
printf 'MongoDB 시험 결과: %s/%s\n' "$run" "$report"
