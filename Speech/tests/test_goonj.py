from config import Config
from goonj_tts import sounds_for, split_names, to_kokoro
from session import SpeechSession, split_for_speech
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


def test_a_long_first_sentence_is_cut_at_a_comma():
    text = "Our Central Library is open from morning to evening, with a digital section. Ask at the desk."
    assert split_for_speech(text) == ["Our Central Library is open from morning to evening,",
                                      "with a digital section.", "Ask at the desk."]


class _Voice:
    by_sentence = says_names = can_prepare = True

    def __init__(self):
        self.made = []

    def synth(self, text, background=False):
        self.made.append((text, background))
        return 24000, text.encode()


def _session(voice, played):
    config = Config()
    return SpeechSession(config, lambda: None, None, voice, is_speech_fn=lambda f: True,
                         player=lambda pcm, *_: played.append(pcm.decode()))


def test_every_part_is_played_in_order():
    played = []
    _session(_Voice(), played).speak_once("One. Two. Three.")
    assert played == ["One.", "Two.", "Three."]


def test_prepare_makes_the_audio_and_plays_nothing():
    voice, played = _Voice(), []
    _session(voice, played).prepare("One. Two.", background=True)
    assert voice.made == [("One.", True), ("Two.", True)] and played == []
