import sys

import emotion_service


def test_no_recognition_flag_really_turns_it_off():
    seen = []
    real_run, argv = emotion_service.run, sys.argv
    emotion_service.run = seen.append
    try:
        sys.argv = ["emotion_service.py", "--no-recognition"]
        emotion_service.main()
    finally:
        emotion_service.run, sys.argv = real_run, argv
    assert seen[0].recognition_enabled is False
