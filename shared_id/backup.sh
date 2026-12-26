#!/usr/bin/env bash
# Usage: backup.sh DATABASE RECIPIENT_FILE PRIVATE_DIRECTORY
set -euo pipefail
umask 077
[[ $# == 3 && $1 =~ ^[a-z][a-z0-9_]{0,62}$ && -f $2 && -d $3 ]] || exit 2
dir=$(realpath "$3")
tmp=$(mktemp "$dir/.snapshot.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT
pg_dump --host=/var/run/postgresql --username=kaskader --no-password \
    --format=custom --no-acl --exclude-table-data=public.django_session \
    --exclude-table-data=public.ecosystem_device "$1" |
    age --encrypt --recipients-file "$2" > "$tmp"
file="$dir/$1-$(date -u +%Y%m%dT%H%M%SZ)-${tmp##*.}.dump.age"
ln "$tmp" "$file"
printf '%s\n' "$file"
