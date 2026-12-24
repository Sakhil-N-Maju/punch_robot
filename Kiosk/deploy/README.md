# Putting Punch on the AXON

Written 2026-12-24. **Not yet run on the board.** Expect to adjust it there.

1. Build the kiosk: `cd punch_kiosk && npm install && npm run build`
2. From the repo root: `sudo sh Kiosk/deploy/install.sh <desktop-username>`
3. Download the speech models into `/opt/punch/models/`:
   - Vosk `vosk-model-small-en-in`
   - Piper voice `en_GB-alan-low.onnx` and its `.onnx.json`
4. In the desktop settings: enable auto-login, rotate the 21.5" screen to
   portrait, make it the primary display, turn screen blanking off.
5. Reboot.

## Face recognition

Needs the converted `.rknn` models, a calibrated threshold and an enrolled
gallery (see `Emotion/README.md`). Once those are in place, enable the Emotion
service.

## Check

    systemctl status punch-web punch-speechd punch-greetingd
    /opt/punch/venv/bin/python3 /opt/punch/Speech/tools/mic_check.py
