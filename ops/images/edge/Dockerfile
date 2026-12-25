FROM nginxinc/nginx-unprivileged@sha256:7377697a821c131a924a7105fafbe7414db4e9fcc77a6f08f776f33f141ec3f8 AS signed_edge
USER root
RUN set -eux; apk update; apk upgrade --simulate; apk upgrade --no-cache; rm -f /var/cache/apk/APKINDEX*.tar.gz; nginx -v; test "$(id -u nginx)" = 101; ! ldd /usr/sbin/nginx | grep 'not found'
USER 101
FROM signed_edge
USER root
RUN set -eux; repo=https://nginx.org/packages/alpine/v3.23/main; test -f /etc/apk/keys/nginx_signing.rsa.pub; apk --repository "$repo" update; apk --repository "$repo" add --simulate --upgrade nginx=1.30.9-r1 nginx-module-geoip=1.30.9-r1 nginx-module-image-filter=1.30.9-r1 nginx-module-xslt=1.30.9-r1 nginx-module-njs=1.30.9.1.0.3-r1; apk --repository "$repo" add --no-cache --upgrade nginx=1.30.9-r1 nginx-module-geoip=1.30.9-r1 nginx-module-image-filter=1.30.9-r1 nginx-module-xslt=1.30.9-r1 nginx-module-njs=1.30.9.1.0.3-r1; rm -f /var/cache/apk/APKINDEX*.tar.gz; nginx -v; test "$(id -u nginx)" = 101; nginx -t
USER 101
