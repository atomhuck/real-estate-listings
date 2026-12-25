FROM eclipse-temurin:21-jre@sha256:29a28010cbba870b62ada5c495c258393aef8476c9ba886059de4901024bbd6b AS signed_jre
USER root
RUN set -eux; apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update; DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade libc6=2.43-2ubuntu2.9 libc-bin=2.43-2ubuntu2.9 libc-gconv-modules-extra=2.43-2ubuntu2.9 locales=2.43-2ubuntu2.9 login.defs=1:4.17.4-2ubuntu3.2 passwd=1:4.17.4-2ubuntu3.2; apt-get clean; rm -rf /var/lib/apt/lists/*
FROM signed_jre
RUN mkdir -p /media/images && chown -R 10001:10001 /media
WORKDIR /app
COPY target/krasnodar-1.0.0-local.jar app.jar
USER 10001:10001
ENTRYPOINT ["java","-XX:MaxRAMPercentage=65","-jar","/app/app.jar"]
