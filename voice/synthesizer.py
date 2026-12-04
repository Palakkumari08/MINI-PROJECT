
MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"


def is_tts_available():
    """Return True if Coqui TTS (XTTS-v2) can be imported in this environment."""
    try:
        from TTS.api import TTS  # noqa: F401
    except Exception:
        return False
    return True


def generate_speech(
    text,
    reference_audio,
    output_audio="clara_response.wav",
    language="hi",
):
    """Generate speech for Clara's response using XTTS-v2."""
    from TTS.api import TTS

    tts = TTS(MODEL_NAME, gpu=False)

    tts.tts_to_file(
        text=text,
        speaker_wav=reference_audio,
        language=language,
        file_path=output_audio,
    )

    return output_audio
