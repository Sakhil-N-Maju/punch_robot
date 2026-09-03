"""Tests for config.py's env-var handling and derived values."""

import importlib
import os


def _fresh_config_module():
    # config.py reads SPEECH_* env vars as dataclass field DEFAULTS, which
    # are evaluated once at class-definition time (module import) -- same
    # pattern as Emotion/config.py. To test env overrides we have to force
    # a re-import after setting the env var, not just re-instantiate.
    import config as config_module
    return importlib.reload(config_module)


def test_defaults_with_no_env():
    for k in list(os.environ):
        if k.startswith("SPEECH_"):
            del os.environ[k]
    config_module = _fresh_config_module()
    cfg = config_module.Config()
    assert cfg.ws_port == 8765
    assert cfg.sample_rate == 16000
    assert cfg.stt_grammar_enabled is False


def test_env_override():
    os.environ["SPEECH_WS_PORT"] = "9999"
    os.environ["SPEECH_STT_GRAMMAR_ENABLED"] = "true"
    try:
        config_module = _fresh_config_module()
        cfg = config_module.Config()
        assert cfg.ws_port == 9999
        assert cfg.stt_grammar_enabled is True
    finally:
        del os.environ["SPEECH_WS_PORT"]
        del os.environ["SPEECH_STT_GRAMMAR_ENABLED"]
        _fresh_config_module()  # restore defaults for any test that runs after this one


def test_frame_bytes():
    config_module = _fresh_config_module()
    cfg = config_module.Config(sample_rate=16000, frame_ms=30)
    # 16000 Hz * 30ms = 480 samples/frame; 2 bytes/sample (int16) = 960 bytes
    assert cfg.frame_bytes() == 960

    cfg2 = config_module.Config(sample_rate=8000, frame_ms=20)
    assert cfg2.frame_bytes() == 320


def test_language_defaults_to_english_model_paths():
    for k in list(os.environ):
        if k.startswith("SPEECH_"):
            del os.environ[k]
    config_module = _fresh_config_module()
    cfg = config_module.Config()
    assert cfg.language == "en"
    assert "en-in" in cfg.stt_model_path
    assert "en_GB" in cfg.tts_model_path


def test_language_hi_picks_hindi_model_defaults():
    os.environ["SPEECH_LANGUAGE"] = "hi"
    try:
        config_module = _fresh_config_module()
        cfg = config_module.Config()
        assert cfg.language == "hi"
        assert "hi-0.22" in cfg.stt_model_path
        assert "hi_IN" in cfg.tts_model_path
    finally:
        del os.environ["SPEECH_LANGUAGE"]
        _fresh_config_module()


def test_explicit_model_path_overrides_language_default():
    os.environ["SPEECH_LANGUAGE"] = "hi"
    os.environ["SPEECH_STT_MODEL_PATH"] = "/custom/path/model"
    try:
        config_module = _fresh_config_module()
        cfg = config_module.Config()
        assert cfg.stt_model_path == "/custom/path/model"
    finally:
        del os.environ["SPEECH_LANGUAGE"]
        del os.environ["SPEECH_STT_MODEL_PATH"]
        _fresh_config_module()


def test_unknown_language_falls_back_to_english_defaults():
    os.environ["SPEECH_LANGUAGE"] = "xx"
    try:
        config_module = _fresh_config_module()
        cfg = config_module.Config()
        assert "en-in" in cfg.stt_model_path
    finally:
        del os.environ["SPEECH_LANGUAGE"]
        _fresh_config_module()
