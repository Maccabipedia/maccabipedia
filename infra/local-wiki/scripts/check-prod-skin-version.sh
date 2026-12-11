#!/usr/bin/env bash
#
# check-prod-skin-version.sh — compare the live prod Maccabipedia skin version
# against the repo's skins/Maccabipedia/skin.json before a deploy.
#
# Reads the version from the API (siteinfo extensions), where the skin is listed
# with type "skin" and its manifest name "MaccabipediaSkin". Special:Version shows
# the same data but answers scripts with 403, so the check never gated from there.
#
# Policy: gate when readable, warn when blocked.
#   - prod readable and repo version NOT strictly newer  -> exit 1 (gate: stop)
#   - prod readable and repo strictly newer              -> exit 0 (proceed)
#   - prod unreadable (edge block / unparseable)         -> exit 0 (warn only)
#
# Usage: bash check-prod-skin-version.sh
set -euo pipefail

SKIN_JSON="skins/Maccabipedia/skin.json"
URL="https://www.maccabipedia.co.il/api.php?action=query&meta=siteinfo&siprop=extensions&format=json"

repo_version="$(jq -r '.version' "$SKIN_JSON")"

json="$(curl -sS --max-time 20 "$URL" 2>/dev/null || true)"
if [ -z "$json" ]; then
    echo "WARN: could not read $URL (empty response — prod edge likely blocking automation)."
    echo "      Verify the live skin version in a browser. Repo version: $repo_version. Proceeding."
    exit 0
fi

prod_version="$(printf '%s' "$json" | jq -r '.query.extensions[]? | select(.type == "skin" and .name == "MaccabipediaSkin") | .version' 2>/dev/null | head -1 || true)"
if [ -z "$prod_version" ] || [ "$prod_version" = "null" ]; then
    echo "WARN: reached the API but could not find the MaccabipediaSkin version."
    echo "      Verify it in a browser (Special:Version). Repo version: $repo_version. Proceeding."
    exit 0
fi

if [ "$prod_version" = "$repo_version" ]; then
    echo "GATE: prod already shows $prod_version == repo $repo_version — nothing to deploy, or you forgot to bump skin.json." >&2
    exit 1
fi

newest="$(printf '%s\n%s\n' "$repo_version" "$prod_version" | sort -V | tail -1)"
if [ "$newest" = "$prod_version" ]; then
    echo "GATE: prod $prod_version is NEWER than repo $repo_version — your branch is behind. Stop." >&2
    exit 1
fi

echo "OK: repo $repo_version > prod $prod_version — proceeding."
