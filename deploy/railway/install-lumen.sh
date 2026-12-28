#!/bin/bash
# Called from deploy/railway/Dockerfile as the frappe user, from the bench root.
# This image's bench treats a local get-app path as a GitHub remote, so the app
# is copied in and installed directly.
set -euo pipefail

if [ -s "$HOME/.nvm/nvm.sh" ]; then
  # shellcheck disable=SC1091
  . "$HOME/.nvm/nvm.sh"
fi
node -v

cp -a /home/frappe/lumen-src apps/lumen_assistant
rm -rf apps/lumen_assistant/.git /home/frappe/lumen-src
./env/bin/pip install -e apps/lumen_assistant

grep -qx lumen_assistant sites/apps.txt || printf '\nlumen_assistant\n' >> sites/apps.txt
./env/bin/python - <<'PY'
import json
from pathlib import Path

path = Path("sites/apps.json")
data = json.loads(path.read_text())
data["lumen_assistant"] = {
    "is_repo": True,
    "resolution": {"commit_hash": None, "branch": "main"},
    "required": [],
    "idx": 3,
    "version": "1.0.0",
}
path.write_text(json.dumps(data, indent=4) + "\n")
PY

bench build --app lumen_assistant
# This image keeps built assets in assets/, outside the sites volume.
ln -sfn "$PWD/apps/lumen_assistant/lumen_assistant/public" assets/lumen_assistant
test -f apps/lumen_assistant/lumen_assistant/www/lumen.html
test -d apps/lumen_assistant/lumen_assistant/public/chat/widget-app
test -f assets/lumen_assistant/images/lumen-animated.svg
test -f assets/lumen_assistant/chat/spa/index.html
