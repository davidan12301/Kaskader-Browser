#!/usr/bin/env bash
# Disposable CI machine only.
set -euo pipefail
umask 077
dir=$(mktemp -d)
trap 'rm -rf -- "$dir"' EXIT
age-keygen -o "$dir/key"
age-keygen -y "$dir/key" > "$dir/public"
install -m 644 "$dir/public" /etc/kaskader/recipients.txt
install -m 644 shared_id/kaskader-backup.{service,timer} /etc/systemd/system/
systemctl daemon-reload
systemd-analyze verify kaskader-backup.service kaskader-backup.timer
count() {
    runuser -u kaskader -- psql -XAt -d "$1" -c "SELECT count(*) FROM $2"
}
source_db=kaskader_service
dest=kaskader_restore_ci
users=$(count "$source_db" auth_user)
[[ $users -gt 0 && $(count "$source_db" django_session) -gt 0 ]]
echo "PGDATABASE=$source_db" > /etc/kaskader/backup.env
systemctl start kaskader-backup.service
files=(/var/lib/kaskader-backups/*.dump.age)
[[ ${#files[@]} == 1 ]]
file=${files[0]}
[[ $(stat -c %a "$file") == 600 ]]
head -c 128 "$file" > "$dir/broken"
if bash shared_id/restore.sh "$dest" "$dir/key" "$dir/broken"; then exit 1; fi
bash shared_id/restore.sh "$dest" "$dir/key" "$file"
if bash shared_id/restore.sh "$dest" "$dir/key" "$file"; then exit 1; fi
[[ $(count "$dest" auth_user) == "$users" ]]
[[ $(count "$dest" django_session) == 0 && $(count "$dest" ecosystem_device) == 0 ]]
[[ $(count "$source_db" django_session) -gt 0 ]]
echo 'Recovery, session exclusion and overwrite protection passed'
