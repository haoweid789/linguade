#!/bin/sh
# 下载 Vosk 德语小模型到 ./models/vosk-de（Compose 会只读挂载到容器 /models）
# 用法：BASE=/opt/auto-deploy/linguade/current sh deploy/fetch-asr-model.sh
set -eu
BASE="${BASE:-/opt/auto-deploy/linguade/current}"
MODEL_DIR="${MODEL_DIR:-$BASE/models}"
URL="${VOSK_MODEL_URL:-https://hf-mirror.com/rhasspy/vosk-models/resolve/main/de/vosk-model-small-de-0.15.zip}"
ZIP_NAME="vosk-model-small-de-0.15"

mkdir -p "$MODEL_DIR"
TMP="$(mktemp /tmp/vosk-de.XXXXXX.zip)"
trap 'rm -f "$TMP"' EXIT

echo "下载 $URL"
curl -fL --retry 3 --connect-timeout 20 -o "$TMP" "$URL"
python3 - "$TMP" "$MODEL_DIR" "$ZIP_NAME" <<'PY'
import os, shutil, sys, zipfile
zip_path, model_dir, zip_name = sys.argv[1:4]
with zipfile.ZipFile(zip_path) as z:
    z.extractall(model_dir)
src = os.path.join(model_dir, zip_name)
dst = os.path.join(model_dir, "vosk-de")
if os.path.isdir(dst):
    shutil.rmtree(dst)
os.replace(src, dst)
print("模型已就绪：" + dst)
PY