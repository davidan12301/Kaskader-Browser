#!/usr/bin/env bash
# Run as root on an isolated recovery host with a local kaskader role.
set -euo pipefail
umask 077
[[ $EUID == 0 && $# == 3 && $1 =~ ^kaskader_restore_[a-z0-9_]{1,40}$ && -f $2 && -f $3 ]] || exit 2
tmp=$(mktemp -d)
trap 'rm -f -- "$tmp/data.dump"; rmdir "$tmp"' EXIT
# Finish authentication before creating a database or executing any SQL.
age --decrypt --identity "$2" --output "$tmp/data.dump" "$3"
socket=/var/run/postgresql
runuser -u postgres -- createdb -h "$socket" -U postgres -T template0 -O kaskader "$1"
runuser -u kaskader -- pg_restore -h "$socket" -U kaskader --no-password \
    --single-transaction --no-owner --no-acl --dbname="$1" < "$tmp/data.dump"
