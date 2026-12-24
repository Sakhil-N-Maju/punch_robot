#!/bin/sh
# Runs inside the desktop session: face on the second display, kiosk on the first.
# ASSUMED, not yet tried on the AXON: the 10.1" face LCD is display 1 and the
# 21.5" touchscreen is display 0 (primary). Change FACE_DISPLAY if reversed.
FACE_DISPLAY="${FACE_DISPLAY:-1}"

(cd /opt/punch/Animation &&
 SDL_VIDEO_FULLSCREEN_DISPLAY="$FACE_DISPLAY" ANIM_FULLSCREEN=1 \
 /opt/punch/venv/bin/python3 animation_service.py) &

BROWSER=$(command -v chromium || command -v chromium-browser) || {
  echo "Chromium is not installed" >&2; exit 1; }

until curl -sf http://127.0.0.1:4173 >/dev/null; do sleep 1; done
exec "$BROWSER" --kiosk --noerrdialogs --disable-infobars \
  --disable-session-crashed-bubble --overscroll-history-navigation=0 \
  --disable-pinch --window-position=0,0 http://127.0.0.1:4173
