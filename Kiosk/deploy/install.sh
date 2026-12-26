#!/bin/sh
# Install Punch on the robot's board. Run from the repo root:
#   sudo sh Kiosk/deploy/install.sh <desktop-username>
# Build the kiosk first:  cd punch_kiosk && npm install && npm run build
set -eu
DESKTOP_USER="${1:?usage: install.sh <desktop-username>}"
[ -f punch_kiosk/dist/index.html ] || { echo "Build the kiosk first" >&2; exit 1; }

id punch >/dev/null 2>&1 || useradd --system --create-home punch
usermod -aG audio,video punch
# /dev/dri/renderD* (the NPU) belongs to the render group.
if getent group render >/dev/null; then usermod -aG render punch; fi

mkdir -p /opt/punch/punch_kiosk /opt/punch/models
# Tracked files only: enrolment photos and other ignored files must never
# reach the robot.
git -c safe.directory="$PWD" archive HEAD Animation Emotion Speech Kiosk | tar -x -C /opt/punch
cp -r punch_kiosk/dist /opt/punch/punch_kiosk/

python3 -m venv --system-site-packages /opt/punch/venv
for r in Animation Emotion Speech Kiosk/greetingd; do
  /opt/punch/venv/bin/pip install -r "$r/requirements.txt"
done
/opt/punch/venv/bin/pip install piper-tts

cp Kiosk/deploy/punch-web.service Speech/punch-speechd.service \
   Kiosk/greetingd/punch-greetingd.service Emotion/*.service /etc/systemd/system/
mkdir -p /etc/systemd/system/punch-speechd.service.d
printf '[Service]\nEnvironment=SPEECH_TTS_BINARY=/opt/punch/venv/bin/piper\n' \
  > /etc/systemd/system/punch-speechd.service.d/piper.conf
# Speech models (needs internet once).
M=/opt/punch/models
if [ ! -d $M/vosk-model-small-en-in ]; then
  curl -fL -o /tmp/vosk.zip https://alphacephei.com/vosk/models/vosk-model-small-en-in-0.4.zip &&
    unzip -q /tmp/vosk.zip -d $M && mv $M/vosk-model-small-en-in-0.4 $M/vosk-model-small-en-in ||
    echo "WARNING: speech recognition model not downloaded" >&2
fi
if [ ! -f $M/piper/en_GB-alan-low.onnx ]; then
  mkdir -p $M/piper
  /opt/punch/venv/bin/python3 -m piper.download_voices en_GB-alan-low --download-dir $M/piper ||
    /opt/punch/venv/bin/python3 -m piper_tts.download_voices en_GB-alan-low --download-dir $M/piper ||
    echo "WARNING: voice not downloaded" >&2
fi

# Better listening (Parakeet) and a natural voice (Kokoro). About 800 MB to
# download. If either fails, the service stays on Vosk and Piper.
G=https://github.com/k2-fsa/sherpa-onnx/releases/download
fetch() {  # <folder> <release/name>
  [ -d "$M/$1" ] && return 0
  curl -fL -o "$M/$1.tar.bz2" "$G/$2.tar.bz2" && tar xjf "$M/$1.tar.bz2" -C $M &&
    mv "$M/${2#*/}" "$M/$1" || echo "WARNING: $1 model not downloaded" >&2
  rm -f "$M/$1.tar.bz2"
}
fetch parakeet asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8
fetch kokoro tts-models/kokoro-en-v0_19
chmod -R a+rX $M
printf '[Service]\nEnvironment=SPEECH_STT_BACKEND=parakeet\nEnvironment=SPEECH_TTS_BACKEND=kokoro\n' \
  > /etc/systemd/system/punch-speechd.service.d/voice.conf

# Eye tracking. Models are ignored by git, so copy them from this folder.
# Without a converted .rknn detector, run detection on the CPU, with no
# recognition (no names, nothing stored).
cp Emotion/models/*.onnx Emotion/models/*.rknn /opt/punch/models/ 2>/dev/null || true
mkdir -p /etc/systemd/system/emotion.service.d
if [ -f /opt/punch/models/scrfd_500m.rknn ]; then
  printf '[Service]\nEnvironment=EMOTION_ZMQ_BIND=tcp://127.0.0.1:5556\n' \
    > /etc/systemd/system/emotion.service.d/punch.conf
else
  [ -f /opt/punch/models/det_500m.onnx ] || {
    echo "Missing Emotion/models/det_500m.onnx (python3 Emotion/tools/fetch_models.py)" >&2; exit 1; }
  /opt/punch/venv/bin/pip install onnxruntime
  cat > /etc/systemd/system/emotion.service.d/punch.conf <<'UNIT'
[Service]
Environment=EMOTION_ZMQ_BIND=tcp://127.0.0.1:5556
Environment=EMOTION_BACKEND=onnx
Environment=EMOTION_DETECTOR_INPUT=320
ExecStart=
ExecStart=/opt/punch/venv/bin/python3 emotion_service.py --no-recognition
UNIT
fi
systemctl daemon-reload
systemctl enable punch-web punch-speechd punch-greetingd emotion

# The face and the browser both need the desktop session, so they start from
# autostart. punch-animationd.service (kmsdrm) is deliberately not enabled.
AUTOSTART="$(getent passwd "$DESKTOP_USER" | cut -d: -f6)/.config/autostart"
mkdir -p "$AUTOSTART"
cat > "$AUTOSTART/punch.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Punch screens
Exec=sh /opt/punch/Kiosk/deploy/punch-screens.sh
DESKTOP
chown -R "$DESKTOP_USER" "$AUTOSTART"

echo "Installed. Eye tracking is on; face recognition is not: see Kiosk/deploy/README.md"
