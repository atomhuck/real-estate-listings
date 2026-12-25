# Подготовка запуска Java-сайта на VPS (production profile)

**Сейчас выполнена только локальная подготовка и изолированные проверки.** Действующий Timeweb shared hosting, SSH, DNS, домен, боевая БД и реальная почта не менялись. На обычном shared-тарифе, где нельзя запустить долгоживущие JVM/PostgreSQL/Docker-службы, этот Compose не разворачивается. Нужен отдельно подтверждённый Linux VPS с x86_64, Docker Engine/Compose, достаточными RAM/диском, firewall, TLS-сертификатом, портами 80/443 и регулярным резервным копированием. Git push или запуск `docker compose --build` на shared сами по себе не деплоят этот сайт.

## 1. Что переносим (до любой внешней авторизации ничего не отправлять)

Production source set: Java backend, `compose.production.yaml`, отдельные overlays `compose.production-delivery.yaml` и `compose.production-probe.yaml`, `ops/db`, `ops/edge/production-nginx.conf.template`, `ops/production/*.sh`, `tools/production/*.py`, `tools/branding/prepare_production.py` с public assets, инструкции. Не переносить в Git `backend/target`, Docker contexts с произвольными файлами, `*.sql.gz`, `*.dump`, media реального сайта, `.local-secrets`, архивы, private logs, `runtime.env`, owner configuration, TLS keys, SMTP/DB secrets.

Выбранные production Docker образы имеют **локальные** теги, их нельзя просто скачать через публичный Docker Hub. Поддерживаемая исполнимая процедура — приватный bundle из проверенных local images (только web+PG+edge, не Mailpit). `ops/production/production-image-lock.json` содержит точные проверенные Linux amd64 image IDs и теги.

На ПК, только после финальной локальной приёмки:

```powershell
python tools/production/export_bundle.py --output "<новый абсолютный приватный каталог вне Git/OneDrive>" --confirm EXPORT-LOCAL-VERIFIED-IMAGES
```

Скрипт проверяет локальный Docker context, точные image IDs/платформу, запас диска, сохраняет только 3 явных образа в `stack.tar` через `docker save`, пишет `images.lock.json`, `SHA256SUMS`. Никаких реальных данных, deployment environment или ключей в bundle. Не отправляет его, не делает push/pull/deploy. При частичном сбое новый каталог **не** считается утверждённым bundle.

Когда владелец отдельно подтвердит конкретный VPS и его fingerprint, можно приватно передать ровно 3 файла по авторизованному SCP/SFTP в закрытый каталог VPS. Пример, **не команда к немедленному выполнению**:

```bash
scp stack.tar images.lock.json SHA256SUMS operator@<подтверждённый-VPS>:/srv/krasnodar/images/
```

На подтверждённом VPS после source transfer (оператор выполняет вручную):

```bash
bash ops/production/import-image-bundle.sh /srv/krasnodar/images
```

Этот wrapper делает `sha256sum -c SHA256SUMS`, `docker load -i stack.tar`, затем сверяет все три локальные тега и exact image IDs. Ничего не запускает и не публикует; требуется Linux x86_64 и совместимый Docker image store. Если `docker load` возвращает другой image ID (например, иной storage backend), остановиться и квалифицировать этот образ, не обходить сверку. Не использовать `docker pull krasnodar-security-candidate:...`: это не публичные образы.

Альтернативно можно отдельно воспроизвести pinned official vendor base/update recipes и собрать новый image, но тогда другой digest — новый артефакт, нуждается в собственной проверке. Dockerfile.production специально требует явно выбранный runtime base image; локальная сборка использовала security-patched Temurin 21 base.

## 2. Настройки и секреты только вне source/Git

Создать отдельный приватный deployment каталог (пример `/srv/krasnodar/deployment`) с правами 0700, вложенные `secrets/`, `branding/`; не передавать конфигурацию через Git и не вставлять действующие credentials в сообщения. Производственный образ никогда не содержит этих файлов.

Владелец готовит:
- `production-config.json` (схема и пример полей ниже, без паролей);
- отдельные файлы `secrets/root`, `migrator`, `app` с новыми сильными DB паролями, каждый без CR/LF/лишних пробелов (минимум 24 байта);
- `secrets/smtp_username`, `smtp_password` (провайдерский пароль/app password, минимум 8 символов);
- `secrets/mail_from` и `mail_to`: ровно по одному явному рабочему email; не `example.invalid`. Эти адреса определяют envelope sender и единственного получателя уведомления. Email из формы **не** используется как From/To, рассылки по спискам нет;
- `secrets/edge_token`: криптографически случайные 64 hex-символа, отдельный секрет доверенного edge;
- `secrets/tls_cert` (fullchain PEM для домена) и `secrets/tls_key` (приватный ключ), проверка SAN/срока/совпадения ключа и сертификата перед запуском; продление сертификата отдельный процесс;
- owner branding JSON по `PRODUCTION-BRANDING.md`: публичные контакты, fixed canonical origin, Yandex map disabled/mock/yandex; production actual mock запрещён. Browser key, если нужен yandex, предоставляется отдельно как ограниченный доменом browser key; он виден браузеру по природе SDK, не является серверным ключом, не коммитится. Внешний Яндекс SDK и реальное ограничение домена/ключа не проверялись.

Пример **не заполненный для запуска** production-config.json:

```json
{
  "public_origin": "https://<подтверждённый-домен>",
  "bind_address": "<IPv4 VPS, подтверждённый оператором>",
  "http_port": 80,
  "https_port": 443,
  "project": "krasnodar-production-<уникальная-метка>",
  "web_image": "<точный локально загруженный production web tag из images.lock.json>",
  "smtp_host": "<утверждённый SMTP submission FQDN>",
  "smtp_port": 587,
  "smtp_tls_mode": "starttls",
  "mail_mode": "quarantine",
  "mail_delivery_approval": "",
  "external_listener_approval": "explicit-external-listener-approved",
  "data_subnet": "<отдельная свободная RFC1918 IPv4 /24..28>",
  "frontend_subnet": "<отдельная свободная RFC1918 IPv4 /24..28>",
  "ingress_subnet": "<отдельная свободная RFC1918 IPv4 /24..28>",
  "smtp_egress_subnet": "<отдельная свободная RFC1918 IPv4 /24..28>"
}
```

Не использовать эти placeholders буквально. В actual production допустимы 587/STARTTLS required и 465/implicit TLS (в обоих случаях auth + обязательная проверка сертификата/hostname, TLSv1.2/1.3, без trust-all). Подтвердить поддержку провайдером; fake STARTTLS проверяется локально, реальный endpoint не тестировался. Локальный synthetic fixture отдельно использует `explicit-local-fixture`, `.invalid`, fake TLS, loopback high ports; эти параметры не являются production.

Запуск генераторов не поднимает контейнеры и не публикует порты:

```bash
python3 tools/branding/prepare_production.py --deployment-dir /srv/krasnodar/deployment
python3 tools/production/prepare_profile.py --deployment-dir /srv/krasnodar/deployment
sudo bash ops/production/prepare-acls.sh apply /srv/krasnodar/deployment
sudo bash ops/production/prepare-acls.sh check /srv/krasnodar/deployment
```

Проверить фактические CLI options в исходных `--help` (они описаны в PRODUCTION-BRANDING.md). Генератор создаёт private `runtime.env` с **несекретными** config values и private `edge.conf` с токеном; оба вне source/Git. `prepare-acls.sh` назначает только точечные read ACL для UID70 PostgreSQL, UID10001 web/migrate, UID101 nginx; no world-readable secrets/no group write. Не использовать `chmod 777` или `chmod 644` для private keys, DB/SMTP secrets. Linux bind mounts сохраняют host mode/ACL: Windows fixture не доказывает Windows→Linux filesystem permissions, поэтому production preflight обязателен.

## 3. Что отличает production от локального lab

- `compose.yaml` прежний lab по умолчанию: внутренний Mailpit/lab DB, локальный owner seed, loopback. Production отдельный Compose, никогда не накладывать его на старый lab.
- Production активируется только `SPRING_PROFILES_ACTIVE=production` + `ESTATE_PRODUCTION_ENABLED=explicit-operator-approved`, файл DB secret и точные DB alias/role mandatory. Без явного профиля lab boundary не принимает внешнюю почту/DB.
- Production не имеет `.local-secrets/bootstrap`, не создаёт `local-owner` автоматически. Исторические хеши/сессии не активируются.
- PostgreSQL 17.11 ICU en-US только на **новом именованном volume**. Никаких direct bind/mount прежнего Debian PGDATA на Alpine. Закрытые logical import/pg_restore и actual данные проверены; для будущих composed/decomposed Unicode вариантов возможна разница сортировки, задокументирована отдельно.
- Web running UID10001, RO rootfs, secret mounts ro; отдельные internal data/frontend nets, DB не публикует порт. Nginx edge фиксирует exact public Host/canonical origin, TLS, strips raw client Forwarded/X-Forwarded; Java trusts только exact edge socket+mounted token и HTTPS, secure HttpOnly/SameSite=Lax cookie, URL tracking disabled. Отдельный map viewer CSP, форма не зависит от SDK.
- В quarantine scheduler не берёт outbox lease, не меняет status и не доставляет письма. Заявки продолжают записываться вместе с outbox. Никакого Mailpit в production. По умолчанию web не имеет внешнего egress; для deliver нужно отдельно явное подтверждение и overlay, TLS обязательный.
- Docker bridge сам по себе **не обеспечивает** destination-level SMTP egress allowlist. До deliver на VPS требуется host/provider firewall: исходящие только утверждённый SMTP host/port и необходимые DNS, не открывать произвольный egress; контроль зависит от реального хоста/провайдера и ещё не выполнен. Web ничего не загружает для Яндекс server-side; SDK в браузере, отдельный viewer CSP.

## 4. Порядок будущего внешнего выпуска (только после независимого подтверждения)

1. Проверить конкретный VPS, резервное копирование, доступ, сертификат, ресурсы, порт/bind/firewall, подтверждённый домен. Не указывать публичный listener до явного согласования. Не переносить закрытые данные/артефакты без согласия. Проверить локальные image IDs.
2. На отдельной production-копии: новый проект/новый PGDATA, private deploy config prepared, quarantine. Команда проверки синтаксиса (без печати собранной конфигурации/секретов):

```bash
docker compose --env-file /srv/krasnodar/deployment/runtime.env -f compose.production.yaml config --quiet
```

3. До публикации перенести/восстановить отдельно разрешённый закрытый snapshot **логическим** backup/restore на PostgreSQL; сверить snapshot identity, counts/fields, media SHA, sequences, no historic outbox sends и disabled old account. Не менять боевую MySQL. Это отдельный cutover, не выполнялся локальным production profile. Сначала DB/migrate в закрытом контуре, затем web/edge quarantine после проверки и явного gate.

```bash
# Примеры после согласованных данных, сертификата, firewall и listener:
docker compose --env-file /srv/krasnodar/deployment/runtime.env -f compose.production.yaml up -d --no-build --pull never db migrate
# После отдельной логической миграции/restore и owner provision:
docker compose --env-file /srv/krasnodar/deployment/runtime.env -f compose.production.yaml up -d --no-build --pull never web edge
```

Нельзя использовать существующие 18435/18463 synthetic volumes для production. Нельзя автоматически повторять import поверх изменённой БД. Web и edge запускать только после подтверждённого cutover/bind; локальные тесты использовали отдельный synthetic high-port profile, без внешней публикации.

4. Сначала пройти checks/readiness/HTTPS/page/form + отдельно approved synthetic SMTP probe при quarantine. Если stage approved, настроить firewall destination restriction для SMTP, в owner config `mail_mode=deliver`, `mail_delivery_approval=explicit-mail-delivery-approved`, пересоздать private runtime.env, применять **отдельный** delivery overlay. Это начинает отправку накопленных pending/retry уведомлений только на configured recipient — не делать без отдельного согласия и проверки очереди. Не переигрывать historical outbox. Возврат в quarantine останавливает будущую delivery; уже доставленные письма нельзя отозвать.

```bash
# Только после отдельного разрешения на фактическую delivery:
docker compose --env-file /srv/krasnodar/deployment/runtime.env -f compose.production.yaml -f compose.production-delivery.yaml up -d --no-build --pull never web
```

5. Отдельный одноразовый synthetic SMTP probe не меняет DB/outbox и не содержит lead/PII. В quarantine, после отдельного разрешения на одно тестовое письмо, создать отдельный файл `secrets/mail_test_recipient` (явный единственный адрес, отличный от обычного mail_to; ACL для UID10001). Не включать его в Git. Запустить только специальный manual service, без dependency startup, с явной переменной `PROD_SMTP_PROBE_APPROVAL=explicit-operator-approved` и затем вручную подтвердить строкой `SEND-ONE-SYNTHETIC-SMTP-PROBE`. Нет retry или автоматической рассылки.

```bash
# ПРИМЕР ДЛЯ ОТДЕЛЬНО АВТОРИЗОВАННОГО ТЕСТОВОГО ПИСЬМА; СЕЙЧАС НЕ ВЫПОЛНЯЛОСЬ:
PROD_SMTP_PROBE_APPROVAL=explicit-operator-approved docker compose --env-file /srv/krasnodar/deployment/runtime.env -f compose.production.yaml -f compose.production-probe.yaml --profile smtp-probe run --rm --no-deps smtp-probe
```

Firewall SMTP egress allowlist требуется и для probe. В обычном startup service отсутствует/не запускается. На локальных проверках только fake SMTP, не реальный получатель.

## 5. Владелец и вход в админку (Русская инструкция)

Нельзя получить старый пароль из базы: хранится необратимый BCrypt hash/историческая запись отключена. Локальный `.local-secrets/bootstrap` / `local-owner` — только synthetic lab, **не пароль и не логин production**.

На отдельно восстановленной импортированной production DB, когда новый owner ещё не создан, использовать локальный Linux wrapper:

```bash
bash ops/production/provision-owner.sh <production-project> /srv/krasnodar/deployment <точный-sha256:image-id>
```

Вручную подтвердить `NEW-OWNER <project>`, выбрать **новый** ASCII логин, дважды в скрытом режиме ввести новый уникальный пароль 24–64 байта. Пароль не в аргументах, env, файле или stdout; wrapper проверяет local Unix Docker context, exact image/UID, exact local Alpine DB service, single internal network/no published port, mounted secret permissions; вызывает существующий Java ProvisionNewOwner через stdin. Команда откажет на неимпортированной БД, занятом логине, уже существующем активном владельце. Старые записи не активируются; только одна новая OWNER запись и запись аудита. Не обходить отказ изменением hash/roles вручную. Сохранить новый пароль самостоятельно в своём менеджере паролей, не в репозитории/чатах.

После авторизованного внешнего запуска открыть `https://<домен>/admin/`, ввести только созданные production логин/пароль. После входа:
- **Мой профиль** `/admin/profile/`: текущий пароль, новый и повтор нового, кнопка «Изменить пароль». После смены текущий и другие активные сеансы инвалидируются, войти снова новым паролем. Новый пароль не короче 14 символов (максимум 64 UTF-8 байта), предпочтительно 24+.
- Если забыт пароль сотрудника, другой действующий владелец через `/admin/staff/` выбирает нужную запись, вводит новый пароль, сохраняя нужные права/группы; действует только при наличии OWNER role. Старый пароль восстановить невозможно. Передать новый пароль защищённым способом.
- Если утрачен доступ единственного владельца, без авторизованного восстановительного процесса нельзя создавать новый owner поверх действующего, отключать защиту или добавлять unauthenticated reset. Требуется отдельное согласование. Никаких автоматических администраторов/публичных password reset endpoint.

## 6. Локальные проверки и непроверенные gates

Текущая production подготовка делается в отдельной локальной копии. Maven offline unit/MVC tests, isolated synthetic HTTPS/TLS fake, production boundary negative conditions, map mock/failure/no-JS, owner CLI/browser и GET-only fresh snapshot оцениваются отдельно в отчётах. Реальный SMTP/TLS сертификат, внешний Яндекс SDK/domain key restrictions, реальный VPS filesystem ACL/network firewall, реальные DNS/ports/cutover и post-cutover rollback остаются **непроверенными внешними gate**. Реальные отправки, DNS/SSH/live server operations/Git push не выполнялись. 
