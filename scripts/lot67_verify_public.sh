#!/usr/bin/env bash
set -euo pipefail
umask 077
rm -f -- BarkaTunnel-VPS.txt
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
    bytes=$(stat -c %s "$private/chunk" 2>/dev/null || echo 0)
    bytes=$((bytes + offset))
    if (( bytes > expected_size )); then bytes=$(stat -c %s "$private/chunk" 2>/dev/null || echo 0); fi
    printf 'Réception publique %d/%d octets (%d %%)\n' "$bytes" "$expected_size" "$((100 * bytes / expected_size))"
  done
}
# Keep only signed prefixes. Resume with an explicit validator, never a bare Range.
offset=0
etag=''
deadline=$((SECONDS + 4200))
for attempt in {1..8}; do
  remaining=$((deadline - SECONDS))
  (( remaining > 0 )) || break
  printf 'Vérification publique %s/8, départ à %d octets.\n' "$attempt" "$offset"
  headers=()
  if (( offset > 0 )); then
    headers=(--header "Range: bytes=$offset-" --header "If-Match: $etag")
  fi
  rm -f -- "$private/chunk"
  : > "$private/headers"
  progress &
  monitor=$!
  rc=0
  status="$(curl --disable --fail --silent --show-error --proto '=https' \
    --dump-header "$private/headers" --header "Accept-Encoding: identity" \
    --connect-timeout 30 --max-time "$remaining" --speed-limit 1024 --speed-time 120 \
    --max-filesize "$expected_size" --write-out '%{http_code}' \
    "${headers[@]}" "$url" --output "$private/chunk")" || rc=$?
  kill "$monitor" 2>/dev/null || true
  wait "$monitor" 2>/dev/null || true
  monitor=''
  bytes=$(stat -c %s "$private/chunk" 2>/dev/null || echo 0)
  printf 'HTTP %s, curl %s, %d octets dans la réponse.\n' "$status" "$rc" "$bytes"
  case "$rc:$status" in
    0:*|5:*|6:*|7:*|16:*|18:*|28:*|52:*|55:*|56:*|92:*|22:408|22:429|22:500|22:502|22:503|22:504) ;;
    22:412) echo "Version modifiée pendant la reprise. Arrêt." >&2; exit 1 ;;
    *) break ;;
  esac
  if [[ "$status" == 200 || "$status" == 206 ]] && (( bytes > 0 )); then
    # Ignore proxy/1xx headers. Duplicate or inconsistent ranges are invalid.
    final_header() {
      awk -v key="$1:" '
        /^HTTP\// { value=""; count=0; next }
        tolower($1)==key {
          sub(/^[^:]+:[[:space:]]*/, ""); sub(/[[:space:]]+$/, "")
          value=$0; count++
        }
        END { if (count>1 || (count==1 && !length(value))) exit 1; print value }
      ' "$private/headers"
    }
    tag="$(final_header etag)"
    range="$(final_header content-range)"
    if [[ "$status" == 206 ]]; then
      if (( offset == 0 || offset + bytes > expected_size )) ||
         [[ "$etag" != "$tag" || "$range" != "bytes $offset-$((expected_size-1))/$expected_size" ]]; then
        echo "Réponse partielle incohérente. Reprise refusée." >&2
        exit 1
      fi
      cat "$private/chunk" >> "$private/public.apk"
    else
      # A proxy may ignore Range. A 200 always starts from byte zero.
      if [[ -n "$range" && "$range" != "bytes 0-$((expected_size-1))/$expected_size" ]]; then
        echo "Content-Range incompatible avec un APK complet." >&2
        exit 1
      fi
      mv -f -- "$private/chunk" "$private/public.apk"
    fi
    received="$(stat -c %s "$private/public.apk")"
    if (( rc != 0 )); then
      offset=0
      if (( received < expected_size )) && [[ "$tag" =~ ^\"[0-9a-f]{64}\"$ ]]; then
        cmp -s -n "$received" "$apk" "$private/public.apk" || {
          echo "Les octets reçus diffèrent de l’APK signé. Reprise refusée." >&2
          exit 1
        }
        offset=$received
        etag=$tag
      fi
    fi
  elif (( rc == 0 )); then
    echo "Réponse vide ou inattendue." >&2
    exit 1
  fi
  if (( rc == 0 )); then
    if (( received != expected_size )); then
      echo "$received/$expected_size octets reçus. Téléchargement refusé." >&2
      exit 1
    fi
    actual="$(sha256sum "$private/public.apk" | cut -d ' ' -f 1)"
    if [[ "$actual" != "$expected" ]]; then
      printf 'SHA-256 attendu %s, reçu %s.\n' "$expected" "$actual" >&2
      echo "L’APK public diffère de l’artefact signé. Ne pas le distribuer." >&2
      exit 1
    fi
    printf '%s\n' "$url" "$GITHUB_SHA" "$expected" > BarkaTunnel-VPS.txt
    echo "Fichier public intégral vérifié par SHA-256 sur $url"
    exit 0
  fi
  if (( attempt < 8 )); then sleep 5; fi
done
echo "Vérification incomplète. Relancez uniquement la tâche en échec, sans redéployer." >&2
exit 1
