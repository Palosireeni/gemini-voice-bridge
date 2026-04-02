import base64
import audioop
import numpy as np


def twilio_to_gemini(payload_b64: str) -> bytes:
    """Convert Twilio mulaw 8kHz base64 -> PCM 16-bit 16kHz for Gemini."""
    raw = base64.b64decode(payload_b64)
    # mulaw -> PCM 16-bit
    pcm_8k = audioop.ulaw2lin(raw, 2)
    # Resample 8kHz -> 16kHz (double each sample)
    samples = np.frombuffer(pcm_8k, dtype=np.int16)
    resampled = np.repeat(samples, 2)
    return resampled.tobytes()


def gemini_to_twilio(pcm_24k: bytes) -> str:
    """Convert Gemini PCM 16-bit 24kHz -> Twilio mulaw 8kHz base64."""
    # Resample 24kHz -> 8kHz (take every 3rd sample)
    samples = np.frombuffer(pcm_24k, dtype=np.int16)
    resampled = samples[::3]
    pcm_8k = resampled.tobytes()
    # PCM -> mulaw
    mulaw = audioop.lin2ulaw(pcm_8k, 2)
    return base64.b64encode(mulaw).decode("ascii")
