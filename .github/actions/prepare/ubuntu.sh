#!/usr/bin/env bash
# ubuntu.sh <folder> <package>...
# Installs packages from the folder, and downloads them into it if it does not exist yet.
set -euo pipefail
folder=$1
shift

download() {
  # What has arrived is kept for the next attempt.
  local patient=(-o Acquire::http::Timeout=15 -o Acquire::Retries=2)
  sudo timeout 60 apt-get update -q "${patient[@]}" &&
    sudo timeout 120 apt-get install -yq --download-only "${patient[@]}" \
      -o Dir::Cache::archives="$folder" "$@"
}

if [ ! -d "$folder" ]; then
  mkdir -p "$folder/partial"
  for attempt in 1 2 3 4; do
    if download "$@"; then break; fi
    echo "Attempt $attempt did not finish."
    [ "$attempt" -lt 4 ] || exit 1
  done
  sudo rm -rf "$folder/partial" "$folder/lock"
  sudo chown -R "$USER" "$folder"
fi

shopt -s nullglob
packages=("$folder"/*.deb)
if [ ${#packages[@]} -gt 0 ]; then
  sudo apt-get install -yq "${packages[@]}"
fi
