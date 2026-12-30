FROM python:3.12-slim AS sources
WORKDIR /src
COPY verification/transition/ verification/transition/
COPY portal/ portal/
RUN --mount=type=cache,target=/src/build/inputs python3 portal/prepare.py

FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY --from=sources /src/build/portal/ ./
RUN --mount=type=cache,target=/root/.m2 mvn -B -ntp -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN mkdir data && chown 10001:10001 data
COPY --from=build /src/app/target/portal.jar ./portal.jar
COPY portal/start.sh ./start.sh
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=45s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/public/login.html > /dev/null || exit 1
ENTRYPOINT ["sh", "/app/start.sh"]
