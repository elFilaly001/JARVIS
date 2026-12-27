#!/bin/bash
# Scores the old Jarvis. He sees a throwaway copy of his own folder and empty projects with the right names; no screen, sound,
# internet or home folder. Only Ollama is let in.   ./old.sh ["group,group" [name]]  ("again" = only what needed the model the last time)   ->  results/old[-groups].json, or results/<name>.json
set -e
cd "$(dirname "$0")"; mkdir -p results; OLD="$HOME/Documents/JARVIS"; W=$(mktemp -d); trap 'kill $P 2>/dev/null; rm -rf "$W"' EXIT
OUT="$PWD/results/${2:-old${1:+-$1}}.json"
python3 -c 'import json,sys,score; g=sys.argv[2]; slow={k for k,v in json.load(open("results/old.json")).items() if v["seconds"]>.3} if g=="again" else (); json.dump([c for c in score.cases() if not g or c["group"] in g.split(",") or c["say"] in slow], open(sys.argv[1],"w"))' "$W/cases.json" "${1:-}"
mkdir -p "$W/docs"; for p in 3totem AJFL-Portfolio Dor/dor-back Dor/dor-front Taxi/taxi-web-back Taxi/taxiwebfront Taxi/Taxi/taxi-back Taxi/Taxi/TaxiFront test-project time table-time called-in-my-time Yassaber; do a=x
  mkdir -p "$W/docs/$p/node_modules"; case $p in *back*) d='"@nestjs/core":"12"';; *TaxiFront) d='"react-native":"0.85","react":"19"'; a='react-native run-android';; *) d='"next":"16","react":"19"';; esac
  echo "{\"name\":\"$(basename "$p" | tr A-Z a-z)\",\"scripts\":{\"dev\":\"x\",\"start:dev\":\"x\",\"android\":\"$a\"},\"dependencies\":{$d}}" > "$W/docs/$p/package.json"; done
echo 'services: {}' | tee "$W/docs/Dor/dor-back/docker-compose.yml" > "$W/docs/Taxi/Taxi/taxi-back/docker-compose.yml"
S="$HOME/.local/share/Steam"; mkdir -p "$W/steam/steamapps"; for l in $(sed -n 's/.*"path"[^"]*"\(.*\)"/\1/p' "$S/steamapps/libraryfolders.vdf"); do cp "$l"/steamapps/appmanifest_*.acf "$W/steam/steamapps/" 2>/dev/null || true; done  # names of games only
mkdir "$W/out"; echo '127.0.0.1 localhost' > "$W/hosts"
socat UNIX-LISTEN:"$W/ollama.sock",fork,mode=600 TCP:127.0.0.1:11434 & P=$!
bwrap --unshare-all --die-with-parent --new-session --clearenv --setenv HOME "$HOME" --setenv PATH /usr/bin:/bin --setenv PYTHONDONTWRITEBYTECODE 1 --setenv TZ "$(cat /etc/timezone)" --setenv LANG C.UTF-8 \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --ro-bind /usr/share/zoneinfo /usr/share/zoneinfo --ro-bind "$W/hosts" /etc/hosts --proc /proc --dev /dev --tmpfs /tmp \
  --ro-bind "$W/steam" "$S" --bind "$W/docs" "$HOME/Documents" --overlay-src "$OLD" --tmp-overlay "$OLD" --ro-bind "$W/ollama.sock" /run/ollama.sock --ro-bind "$W/cases.json" /tmp/cases.json --bind "$W/out" /tmp/out --ro-bind "$PWD/old.py" /tmp/old.py --chdir "$OLD" \
  bash -c 'socat TCP-LISTEN:11434,bind=127.0.0.1,fork,reuseaddr UNIX-CONNECT:/run/ollama.sock & sleep .5; .venv/bin/python /tmp/old.py /tmp/cases.json /tmp/out/r.json > /tmp/out/log.txt 2> >(tee /tmp/out/err.txt >&2)' || tail -5 "$W/out/err.txt"
cp "$W/out/r.json" "$OUT"
