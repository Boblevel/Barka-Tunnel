#!/usr/bin/env bash
set -euo pipefail
umask 077
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ ]]
url="https://api.rhaffservice.com/downloads/BarkaTunnel.apk"
# Use the signed artifact from this run, never a digest from the public host.
apk=BarkaTunnel-release.apk
expected="$(sha256sum "$apk" | cut -d ' ' -f 1)"
[[ "$(cat "$apk.sha256")" == "$expected  $apk" ]] || {
  echo "Empreinte de l’artefact GitHub incorrecte." >&2
  exit 1
}
expected_size="$(stat -c %s "$apk")"
(( expected_size > 0 ))
private="$(mktemp -d "${RUNNER_TEMP:?}/barka-public.XXXXXXXX")"
monitor=''
cleanup() {
  if [[ -n "$monitor" ]]; then kill "$monitor" 2>/dev/null || true; fi
  rm -rf -- "$private"
}
trap cleanup EXIT
progress() {
  trap 'kill "${timer:-}" 2>/dev/null || true; exit 0' TERM
  while true; do
    sleep 60 &
    timer=$!
    wait "$timer"
    bytes=$(stat -c %s "$private/public.apk" 2>/dev/null || echo 0)
    printf 'Réception publique %d/%d octets (%d %%)\n' "$bytes" "$expected_size" "$((100 * bytes / expected_size))"
  done
}
# Two whole responses at most. Never splice ranges from different APKs.
for attempt in 1 2; do
  printf 'Vérification publique %s/2, fichier entier.\n' "$attempt"
  rm -f -- "$private/public.apk" "$private/headers"
  progress &
  monitor=$!
  rc=0
  status="$(curl --disable --fail --silent --show-error --proto '=https' \
    --dump-header "$private/headers" --header "Accept-Encoding: identity" \
    --connect-timeout 30 --max-time 2100 --speed-limit 1024 --speed-time 120 \
    --max-filesize "$expected_size" --write-out '%{http_code}' \
    "$url" --output "$private/public.apk")" || rc=$?
  kill "$monitor" 2>/dev/null || true
  wait "$monitor" 2>/dev/null || true
  monitor=''
  received=$(stat -c %s "$private/public.apk" 2>/dev/null || echo 0)
  printf 'HTTP %s, curl %s, %d/%d octets reçus.\n' "$status" "$rc" "$received" "$expected_size"
  if (( rc == 0 )); then
    if [[ "$status" != 200 || "$received" != "$expected_size" ]]; then
      echo "HTTP 200 et $expected_size octets attendus. Téléchargement refusé." >&2
      exit 1
    fi
    actual="$(sha256sum "$private/public.apk" | cut -d ' ' -f 1)"
    if [[ "$actual" != "$expected" ]]; then
      printf 'SHA-256 attendu %s, reçu %s.\n' "$expected" "$actual" >&2
      echo "L’APK public diffère de l’artefact signé. Ne pas le distribuer." >&2
      exit 1
    fi
    # Accept-Ranges advertises a capability, not the extent of this response.
    # Ignore proxy/1xx headers and check only the final response for partial data.
    if ! awk -v size="$expected_size" '
      /^HTTP\// { partial=0; next }
      tolower($0) ~ /^content-range:/ {
        sub(/^[^:]+:[[:space:]]*/, "")
        sub(/\r$/, "")
        if (NF != 2 || tolower($1) != "bytes" || $2 != ("0-" (size-1) "/" size)) partial=1
      }
      END { exit partial }
    ' "$private/headers"; then
      echo "Content-Range incompatible avec un APK complet de $expected_size octets." >&2
      exit 1
    fi
    printf '%s\n' "$url" "$GITHUB_SHA" "$expected" > BarkaTunnel-VPS.txt
    echo "Fichier public intégral vérifié par SHA-256 sur $url"
    exit 0
  fi
  case "$rc:$status" in
    5:*|6:*|7:*|18:*|28:*|52:*|55:*|56:*|92:*|22:502|22:503|22:504) ;;
    *) break ;;
  esac
  if (( attempt == 1 )); then sleep 5; fi
done
echo "Vérification incomplète. Relancez uniquement la tâche en échec, sans redéployer." >&2
exit 1
