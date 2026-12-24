#!/bin/sh
# Install Punch on the robot's board. Run from the repo root:
#   sudo sh Kiosk/deploy/install.sh <desktop-username>
# Build the kiosk first:  cd punch_kiosk && npm install && npm run build
set -eu
DESKTOP_USER="${1:?usage: install.sh <desktop-username>}"
[ -f punch_kiosk/dist/index.html ] || { echo "Build the kiosk first" >&2; exit 1; }

id punch >/dev/null 2>&1 || useradd --system --create-home punch
usermod -aG audio,video punch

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
systemctl daemon-reload
systemctl enable punch-web punch-speechd punch-greetingd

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

echo "Installed. Face recognition is not enabled yet: see Kiosk/deploy/README.md"
