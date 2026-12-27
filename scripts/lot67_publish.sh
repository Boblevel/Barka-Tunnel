#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
: "${BARKA_VPS_HOST:?Secret BARKA_VPS_HOST manquant}" "${BARKA_VPS_USER:?Secret BARKA_VPS_USER manquant}" "${BARKA_VPS_SSH_KEY:?Secret BARKA_VPS_SSH_KEY manquant}"
port="${BARKA_VPS_PORT:-22}"
[[ "$port" =~ ^[0-9]+$ && "$port" -ge 1 && "$port" -le 65535 ]]
[[ "$BARKA_VPS_HOST" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ ]]
[[ "$BARKA_VPS_USER" =~ ^[A-Za-z_][A-Za-z0-9_-]*$ ]]
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ ]]
case "$#:${1:-}" in
  0:)
    sha256sum -c BarkaTunnel-release.apk.sha256
    expected="$(sha256sum BarkaTunnel-release.apk | cut -d ' ' -f 1)";;
  1:--panels-only) ;;
  *) echo "Option de publication non reconnue." >&2; exit 2;;
esac
private="$(mktemp -d "$RUNNER_TEMP/barka-apk-ssh.XXXXXXXX")"
trap 'rm -rf -- "$private"' EXIT
printf '%s\n' "$BARKA_VPS_SSH_KEY" > "$private/key"
if [[ -n "${BARKA_VPS_KNOWN_HOSTS:-}" ]]; then
  printf '%s\n' "$BARKA_VPS_KNOWN_HOSTS" > "$private/known_hosts"
else
  ssh-keyscan -T 20 -H -p "$port" "$BARKA_VPS_HOST" > "$private/known_hosts"
fi
test -s "$private/known_hosts"
opts=(-o BatchMode=yes -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$private/known_hosts" -o ConnectTimeout=30 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -i "$private/key")
host="$BARKA_VPS_USER@$BARKA_VPS_HOST"
# One private staging directory for this run only. Never retry an installer:
# a lost SSH acknowledgement does not mean that an installation failed.
remote=''
for attempt in 1 2 3; do
  if remote="$(timeout -k 5 45 ssh -T "${opts[@]}" -p "$port" "$host" 'umask 077; mktemp -d /tmp/barka-apk-lot67.XXXXXXXX')" &&
     [[ "$remote" =~ ^/tmp/barka-apk-lot67\.[A-Za-z0-9]{8}$ ]]; then
    break
  fi
  remote=''
  sleep "$((attempt * 3))"
done
[[ -n "$remote" ]] || { echo "Dossier temporaire VPS inaccessible. Publication arrêtée." >&2; exit 1; }
cleanup_upload() {
  timeout -k 5 40 ssh -T "${opts[@]}" -p "$port" "$host" "cd '$remote' && rm -f -- upload.part upload.lock apk.plan apk.bytes SHA256SUMS lot67_install_backend.py lot67_backend_patch.json lot49_install_apk.py BarkaTunnel-release.apk && rmdir '$remote'" ||
    echo "Nettoyage du dossier temporaire VPS non confirmé." >&2
  rm -rf -- "$private"
}
trap cleanup_upload EXIT

if [[ ${1:-} == --panels-only ]]; then
  # Send only the panel delta from this commit, never historical migrations.
  git show 'HEAD^:scripts/lot67_backend_patch.json' > "$private/base.json"
  python3 - "$private" <<'PYTHON'
import json, sys, subprocess
from pathlib import Path
from scripts.lot67_install_backend import merge
work = Path(sys.argv[1])
old = json.loads((work / 'base.json').read_text())
new = json.loads(Path('scripts/lot67_backend_patch.json').read_text())
allowed = {'admin_panel.py', 'reseller_panel.py', 'main.py', 'suggestions.py',
           'resellers.py', 'reseller_quotas.py', 'request_protection.py', 'support_config.py', 'vpn_drafts.py', 'pricing.py'}
delta = []
if len(new) < len(old):
    sys.exit('Historique de déploiement incomplet')
for i, change in enumerate(new):
    if i < len(old):
        if change == old[i]:
            continue
        matches = [text for text in change['old'] if text.startswith(old[i]['new'])]
        if change['file'] != old[i]['file'] or len(matches) != 1:
            sys.exit('Base du correctif non reconnue')
        change = dict(change, old=matches)
    delta.append(change)
if {change['file'] for change in delta} != allowed:
    sys.exit('Périmètre du correctif différent')
(work / 'app').mkdir()
for name in allowed:
    (work / 'app' / name).write_bytes(subprocess.check_output(['git', 'show', 'HEAD^:backend/app/' + name]))
for name, source in merge(work, delta).items():
    if source != (Path('backend/app') / name).read_text():
        sys.exit('Correctif incomplet')
(work / 'lot67_backend_patch.json').write_text(json.dumps(delta, ensure_ascii=False))
PYTHON
  cp scripts/lot67_install_backend.py "$private/"
  (cd "$private"
   sha256sum lot67_install_backend.py lot67_backend_patch.json > SHA256SUMS
   tar -czf panels.tar.gz lot67_install_backend.py lot67_backend_patch.json SHA256SUMS)
  digest="$(sha256sum "$private/panels.tar.gz" | cut -d ' ' -f1)"
  ready=false
  for attempt in 1 2 3; do
    if timeout -k 5 100 ssh -T "${opts[@]}" -p "$port" "$host" "cd '$remote' && cat > upload.part && echo '$digest  upload.part' | sha256sum -c - && tar -xzf upload.part && sha256sum -c SHA256SUMS" < "$private/panels.tar.gz"; then
      ready=true
      break
    fi
    sleep "$((attempt * 3))"
  done
  [[ "$ready" == true ]] || { echo 'Transfert des panels non validé. Aucun déploiement.' >&2; exit 1; }
  ssh -T "${opts[@]}" -p "$port" "$host" "python3 '$remote/lot67_install_backend.py' '$remote/lot67_backend_patch.json'"
  echo 'Panels publiés et vérifiés.'
  exit 0
fi

# Inventory the live APK read-only. If unavailable, send all bytes.
helper=scripts/lot67_apk_delta.py
if ! timeout -k 5 60 ssh -T "${opts[@]}" -p "$port" "$host" "cd '$remote' && python3 - index" < "$helper" > "$private/index.json"; then
  echo "Index APK indisponible. Transfert complet." >&2
  printf '{}\n' > "$private/index.json"
fi
python3 "$helper" prepare "$private"
# No credentials, index or build directory in the upload.
files=(lot49_install_apk.py lot67_install_backend.py lot67_backend_patch.json)
bundle="$private/upload.tar.gz"
{
  printf '%s  BarkaTunnel-release.apk\n' "$expected"
  (cd scripts && sha256sum "${files[@]}")
} > "$private/SHA256SUMS"
tar -czf "$bundle" -C "$private" SHA256SUMS apk.plan apk.bytes -C "$PWD/scripts" "${files[@]}"
total=$(stat -c %s "$bundle")
printf 'Archive à transférer : %d octets.\n' "$total"
digest=$(sha256sum "$bundle" | cut -d ' ' -f1)
# Lock out a previous receiver still draining its SSH connection. Check the
# byte count again under lock so a reconnect can never append at a stale offset.
stage="set -e; umask 077; cd '$remote'; exec 9>upload.lock; flock -w 10 9"
# Shared budget for all attempts, leaving time for installation and cleanup.
upload_budget=$((36 * 60))
deadline=$((SECONDS + upload_budget))
# Run over SSH with stdin reserved for the archive. Retry only when the
# receiver stalls or the connection breaks, even on a slow, healthy link.
receiver=$(cat <<'PYTHON'
import os, select, sys, time

offset, total = map(int, sys.argv[1:])
with open("upload.part", "ab") as out:
    if os.fstat(out.fileno()).st_size != offset:
        sys.exit("Position de reprise modifiée.")
    count = offset
    report = time.monotonic() + 30
    while count < total:
        if not select.select([0], [], [], 120)[0]:
            sys.exit("Aucune donnée reçue depuis 120 secondes.")
        data = os.read(0, min(131072, total - count))
        if not data:
            sys.exit("Transfert incomplet.")
        out.write(data)
        count += len(data)
        if time.monotonic() >= report or count == total:
            out.flush()
            print(f"Réception VPS {100 * count / total:.1f}% ({count}/{total} octets)", flush=True)
            report = time.monotonic() + 30
PYTHON
)
stage_ssh() {
  local limit=$1 remaining=$((deadline - SECONDS))
  (( remaining > 0 )) || return 124
  if (( limit > remaining )); then limit=$remaining; fi
  timeout -k 5 "$limit" ssh -T "${opts[@]}" -p "$port" "$host" "$stage; $2"
}
upload_once() {
  local info offset prefix
  info=$(stage_ssh 50 'touch upload.part; stat -c %s upload.part; sha256sum upload.part' </dev/null) || return 1
  if [[ ! "$info" =~ ^([0-9]{1,12})[[:space:]]([0-9a-f]{64})[[:space:]]+upload\.part$ ]]; then
    echo "Réponse de reprise VPS invalide." >&2
    return 1
  fi
  offset=${BASH_REMATCH[1]}
  prefix=${BASH_REMATCH[2]}
  if (( offset > total )) || [[ "$(head -c "$offset" "$bundle" | sha256sum | cut -d ' ' -f1)" != "$prefix" ]]; then
    echo "Copie temporaire incohérente. Reprise à zéro."
    stage_ssh 45 ': > upload.part' </dev/null || return 1
    offset=0
  fi
  printf 'Transfert VPS %d/7 — %d sur %d octets déjà vérifiés.\n' "$attempt" "$offset" "$total"
  if (( offset < total )); then
    tail -c "+$((offset + 1))" "$bundle" |
      stage_ssh "$upload_budget" "python3 -c '$receiver' '$offset' '$total'" || return 1
  fi
  # A successful cat alone cannot prove the stream arrived in full.
  stage_ssh 65 "printf '%s  upload.part\\n' '$digest' | sha256sum -c - && tar -xzf upload.part && python3 - restore && sha256sum -c SHA256SUMS" < "$helper"
}
ready=false
for attempt in 1 2 3 4 5 6 7; do
  if upload_once; then ready=true; break; fi
  if (( attempt == 7 || SECONDS + attempt * 4 >= deadline )); then break; fi
  printf 'Transfert interrompu ou non vérifié. Nouvel essai dans %d s.\n' "$((attempt * 4))" >&2
  sleep "$((attempt * 4))"
done
if [[ "$ready" != true ]]; then
  if (( SECONDS + attempt * 4 >= deadline )); then
    echo "Budget de transfert épuisé après $upload_budget secondes maximum." >&2
  fi
  echo "Transfert VPS non validé. Aucun installateur lancé." >&2
  exit 1
fi
echo "Transfert VPS complet. Empreintes des quatre fichiers validées."
ssh "${opts[@]}" -p "$port" "$host" "python3 '$remote/lot67_install_backend.py' '$remote/lot67_backend_patch.json'"
ssh "${opts[@]}" -p "$port" "$host" "python3 '$remote/lot49_install_apk.py' '$remote/BarkaTunnel-release.apk' '$expected'"
echo "Installation VPS terminée. La vérification publique continue dans une tâche séparée."
