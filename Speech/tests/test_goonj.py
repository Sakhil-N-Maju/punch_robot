from goonj_tts import sounds_for, split_names, to_kokoro
from textnorm import for_speech


def test_names_are_found_in_a_sentence():
    pieces = split_names("Welcome to Vidhya Bharathi Nagar, near Kalady.")
    assert [p for p, sounds, _ in pieces if sounds] == ["Vidhya Bharathi Nagar", "Kalady"]


def test_each_name_keeps_its_own_speed():
    sounds, speeds = sounds_for("at Mattoor today", lambda t: "a^ɪ")
    assert sounds == "I mˈʌttˈuːr I."
    assert len(speeds) == len(sounds)
    assert speeds[0] == 1.0 and speeds[sounds.index("m")] == 1.1


def test_espeak_symbols_become_the_models():
    assert to_kokoro("t^ʃˈe^ɪnd^ʒ") == "ʧˈAnʤ"


def test_a_voice_that_says_names_gets_them_unchanged():
    assert for_speech("Adi Shankara", respell=False) == "Adi Shankara"
