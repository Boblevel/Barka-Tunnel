#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
: "${BARKA_VPS_HOST:?Secret BARKA_VPS_HOST manquant}" "${BARKA_VPS_USER:?Secret BARKA_VPS_USER manquant}" "${BARKA_VPS_SSH_KEY:?Secret BARKA_VPS_SSH_KEY manquant}"
port="${BARKA_VPS_PORT:-22}"
[[ "$port" =~ ^[0-9]+$ && "$port" -ge 1 && "$port" -le 65535 ]]
[[ "$BARKA_VPS_HOST" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ ]]
[[ "$BARKA_VPS_USER" =~ ^[A-Za-z_][A-Za-z0-9_-]*$ ]]
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ ]]
sha256sum -c BarkaTunnel-release.apk.sha256
expected="$(sha256sum BarkaTunnel-release.apk | cut -d ' ' -f 1)"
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
  timeout -k 5 40 ssh -T "${opts[@]}" -p "$port" "$host" "cd '$remote' && rm -f -- upload.part upload.lock SHA256SUMS lot67_install_backend.py lot67_backend_patch.json lot49_install_apk.py BarkaTunnel-release.apk && rmdir '$remote'" ||
    echo "Nettoyage du dossier temporaire VPS non confirmé." >&2
  rm -rf -- "$private"
}
trap cleanup_upload EXIT

# Bundle only the four release files. No credentials or build directory.
files=(lot49_install_apk.py lot67_install_backend.py lot67_backend_patch.json)
bundle="$private/upload.tar"
{
  printf '%s  BarkaTunnel-release.apk\n' "$expected"
  (cd scripts && sha256sum "${files[@]}")
} > "$private/SHA256SUMS"
tar -cf "$bundle" BarkaTunnel-release.apk -C "$private" SHA256SUMS -C "$PWD/scripts" "${files[@]}"
total=$(stat -c %s "$bundle")
digest=$(sha256sum "$bundle" | cut -d ' ' -f1)
# Lock out a previous receiver still draining its SSH connection. Check the
# byte count again under lock so a reconnect can never append at a stale offset.
stage="set -e; umask 077; cd '$remote'; exec 9>upload.lock; flock -w 10 9"
# Shared budget for all attempts, leaving time for installation and public checks.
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
  stage_ssh 65 "printf '%s  upload.part\\n' '$digest' | sha256sum -c - && tar -xf upload.part && sha256sum -c SHA256SUMS" </dev/null
}
ready=false
for attempt in 1 2 3 4 5 6 7; do
  if upload_once; then ready=true; break; fi
  if (( attempt == 7 || SECONDS + attempt * 4 >= deadline )); then break; fi
  printf 'Transfert interrompu ou non vérifié. Nouvel essai dans %d s.\n' "$((attempt * 4))" >&2
  sleep "$((attempt * 4))"
done
if [[ "$ready" != true ]]; then
  echo "Transfert VPS non validé. Aucun installateur lancé." >&2
  exit 1
fi
echo "Transfert VPS complet. Empreintes des quatre fichiers validées."
ssh "${opts[@]}" -p "$port" "$host" "python3 '$remote/lot67_install_backend.py' '$remote/lot67_backend_patch.json'"
ssh "${opts[@]}" -p "$port" "$host" "python3 '$remote/lot49_install_apk.py' '$remote/BarkaTunnel-release.apk' '$expected'"
url="https://api.rhaffservice.com/downloads/BarkaTunnel.apk"
# Check the same URL as Android. Each attempt must be one complete response.
expected_size="$(wc -c < BarkaTunnel-release.apk)"
verified=false
for attempt in 1 2 3 4 5 6; do
  printf 'Vérification publique : tentative %s/6 (fichier entier).\n' "$attempt"
  rc=0
  rm -f -- "$private/public.apk" "$private/headers"
  curl --fail --silent --show-error --dump-header "$private/headers" --header "Accept-Encoding: identity" \
    --connect-timeout 30 --max-time 420 --max-filesize "$expected_size" \
    --write-out 'Téléchargement public : HTTP=%{http_code} ; débit=%{speed_download} octets/s ; durée=%{time_total}s\n' \
    "$url" --output "$private/public.apk" || rc=$?
  received=0
  if [[ -f "$private/public.apk" ]]; then
    received="$(wc -c < "$private/public.apk")"
  fi
  if (( rc == 0 && received == expected_size )); then
    if ! grep -Eiq '^accept-ranges:[[:space:]]*none[[:space:]]*$' "$private/headers" ||
       grep -Eiq '^content-range:|^accept-ranges:[[:space:]]*bytes' "$private/headers"; then
      echo 'Le serveur public ne confirme pas le téléchargement en un seul flux.' >&2
      exit 1
    fi
    if [[ "$(sha256sum "$private/public.apk" | cut -d ' ' -f 1)" != "$expected" ]]; then
      echo 'Erreur : SHA256 du téléchargement public incorrect.' >&2
      exit 1
    fi
    verified=true
    break
  fi
  if (( received > expected_size )); then
    echo 'Erreur : taille du téléchargement public incorrecte.' >&2
    exit 1
  fi
  case "$rc" in
    5|6|7|18|28|52|55|56) ;; # Retry transient network errors with a fresh file.
    *) echo "Erreur : téléchargement incomplet, curl=$rc, octets=$received/$expected_size." >&2; exit 1 ;;
  esac
  printf 'Octets reçus avant interruption : %s/%s.\n' "$received" "$expected_size"
done
if [[ "$verified" != true ]]; then
  echo 'Erreur : vérification publique incomplète après six tentatives. APK déjà publié ; intégrité publique non confirmée.' >&2
  exit 1
fi
printf 'APK publié et téléchargement public vérifié : %s\nSHA256=%s\n' "$url" "$expected"
printf '%s\n' "$url" > BarkaTunnel-VPS.txt
printf '%s\n' "$GITHUB_SHA" >> BarkaTunnel-VPS.txt
printf '%s\n' "$expected" >> BarkaTunnel-VPS.txt
