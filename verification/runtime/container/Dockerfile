FROM docker.io/library/maven:3.9.16-eclipse-temurin-8@sha256:0f402712b7a469189cfea5ec69cdcadcb32b22aaf1ea62777ab925c3d8470175 AS line43
COPY --chmod=0444 offline.sh /usr/local/bin/offline.sh
USER 65532:65532
ENTRYPOINT ["/usr/bin/env", "-i", "/bin/bash", "/usr/local/bin/offline.sh", "line43"]

FROM docker.io/library/maven:3.9.16-eclipse-temurin-17@sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584 AS line51
COPY --chmod=0444 offline.sh /usr/local/bin/offline.sh
USER 65532:65532
ENTRYPOINT ["/usr/bin/env", "-i", "/bin/bash", "/usr/local/bin/offline.sh", "line51"]
