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
remote="$(ssh "${opts[@]}" -p "$port" "$host" 'umask 077; mktemp -d /tmp/barka-apk-lot67.XXXXXXXX')"
[[ "$remote" =~ ^/tmp/barka-apk-lot67\.[A-Za-z0-9]{8}$ ]]
cleanup_upload() {
  ssh "${opts[@]}" -p "$port" "$host" "rm -f '$remote/lot67_install_backend.py' '$remote/lot67_backend_patch.json' '$remote/lot49_install_apk.py' '$remote/BarkaTunnel-release.apk'; rmdir '$remote'" || true
  rm -rf -- "$private"
}
trap cleanup_upload EXIT
scp "${opts[@]}" -P "$port" BarkaTunnel-release.apk scripts/lot49_install_apk.py scripts/lot67_install_backend.py scripts/lot67_backend_patch.json "$host:$remote/"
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
