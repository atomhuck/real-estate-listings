#!/bin/sh
set -eu
pw="$(cat /run/secrets/reader)"
case "$pw" in *[!0-9a-f]*|'') exit 1 ;; esac
MYSQL_PWD="$(cat /run/secrets/mysqlroot)" mysql --protocol=socket -uroot <<SQL
CREATE USER 'estate_reader'@'%' IDENTIFIED BY '$pw';
GRANT SELECT ON estate_fixture.* TO 'estate_reader'@'%';
SQL
