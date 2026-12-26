# Putting Punch on the AXON

Written 2026-12-24. **Not yet run on the board.** Expect to adjust it there.

1. Build the kiosk: `cd punch_kiosk && npm install && npm run build`
2. Install the system packages: `sudo apt install libportaudio2 unzip curl`
   and Chromium. Then from the repo root: `sudo sh Kiosk/deploy/install.sh <desktop-username>`
3. The installer also downloads the speech models into `/opt/punch/models/`,
   so the board needs internet for that run. Check it printed no warning.
4. In the desktop settings: enable auto-login, rotate the 21.5" screen to
   portrait, make it the primary display, turn screen blanking off.
5. Reboot.

## Eye tracking

The installer starts face detection, and the eyes follow the nearest visitor.
Without a converted `.rknn` detector it runs on the CPU. Plug in the camera
before rebooting; if it is not device 0, set `EMOTION_CAMERA_DEVICE` in
`/etc/systemd/system/emotion.service.d/punch.conf`.

Stand to one side of the robot and check the eyes turn toward you. To tune,
set these in `punch-screens.sh` before the `animation_service.py` line:
`ANIM_GAZE_MIRROR=0` (eyes turn the wrong way), `ANIM_GAZE_GAIN=1.4` (how far
they move), `ANIM_GAZE_OFFSET_Y` (camera mounted well above or below the eyes).

To try it on a laptop with a webcam first:

    pip install numpy pyzmq pygame opencv-python onnxruntime
    python Emotion/tools/eye_demo.py

## Grievances

Reports from the kiosk are saved on the robot, not emailed anywhere. Someone
has to collect them: `sudo cat /var/lib/punch/grievances.jsonl`.

## Voice

Visitors are greeted aloud on the home screen. If nothing is heard or the mic
fails, check `journalctl -u punch-speechd`: the service runs as its own user,
and the desktop's sound server may be holding the audio device.

## Face recognition

Needs the converted `.rknn` models, a calibrated threshold and an enrolled
gallery (see `Emotion/README.md`). Then run the installer again.

## Check

    systemctl status punch-web punch-speechd punch-greetingd emotion
    /opt/punch/venv/bin/python3 /opt/punch/Speech/tools/mic_check.py
