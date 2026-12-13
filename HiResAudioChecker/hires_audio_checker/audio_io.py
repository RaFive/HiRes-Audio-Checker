from dataclasses import dataclass

import numpy as np
import soundfile as sf

from .constants import LOSSY_FORMATS

MIN_ANALYZABLE_SAMPLES = 4096
PLOT_SEGMENT_SECONDS = 40


@dataclass(frozen=True)
class AudioFormat:
    sample_rate: int
    nyquist: float
    channels: int
    duration: float
    format_name: str
    subtype: str
    is_lossy: bool
    is_float: bool
    is_linear_pcm: bool
    reported_bits: int


def probe_audio_format(filepath: str) -> AudioFormat:
    info = sf.info(filepath)
    sample_rate = info.samplerate
    format_name = (info.format or "UNKNOWN").upper()
    subtype = (info.subtype or "UNKNOWN").upper()

    is_lossy = format_name in LOSSY_FORMATS
    is_float = "FLOAT" in subtype or "DOUBLE" in subtype
    is_linear_pcm = (not is_lossy) and (
        "PCM" in subtype or is_float or format_name in {"WAV", "FLAC", "AIFF", "RF64", "CAF"}
    )

    reported_bits = 16
    if "24" in subtype:
        reported_bits = 24
    elif "32" in subtype or is_float:
        reported_bits = 32
    elif "8" in subtype:
        reported_bits = 8

    return AudioFormat(
        sample_rate=sample_rate,
        nyquist=sample_rate / 2.0,
        channels=info.channels,
        duration=info.duration,
        format_name=format_name,
        subtype=subtype,
        is_lossy=is_lossy,
        is_float=is_float,
        is_linear_pcm=is_linear_pcm,
        reported_bits=reported_bits,
    )


def load_mono_signal(filepath: str) -> np.ndarray:
    data, _ = sf.read(filepath, dtype="float64", always_2d=True)
    mono = np.mean(data, axis=1)
    del data
    if len(mono) < MIN_ANALYZABLE_SAMPLES:
        raise ValueError("Audio is too short to analyze.")
    return mono


def select_loudest_segment(mono: np.ndarray, sample_rate: int) -> np.ndarray:
    frame_len = sample_rate
    num_frames = max(1, len(mono) // frame_len)
    rms_per_frame = [
        float(np.sqrt(np.mean(mono[i * frame_len : (i + 1) * frame_len] ** 2)))
        for i in range(num_frames)
    ]
    loudest_frame = int(np.argmax(rms_per_frame))
    segment_len = min(len(mono), sample_rate * PLOT_SEGMENT_SECONDS)
    start = max(0, min(loudest_frame * frame_len, len(mono) - segment_len))
    return mono[start : start + segment_len].copy()
