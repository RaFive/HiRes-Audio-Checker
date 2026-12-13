from dataclasses import dataclass

import numpy as np

from .spectrum import SpectrumProfile

ULTRASONIC_START_HZ = 26000
ULTRASONIC_EMPTY_REL_PEAK_DB = -75.0
ULTRASONIC_EMPTY_ABS_DB = -105.0


@dataclass
class UltrasonicEvidence:
    rel_peak_db: float | None
    abs_db: float | None
    is_empty: bool


@dataclass
class InterpolationEvidence:
    detected: bool
    peak_ratio: float


class UltrasonicAnalyzer:
    def analyze(self, profile: SpectrumProfile, sr: int, nyquist: float) -> UltrasonicEvidence:
        if sr > 48000 and nyquist > 26500:
            band = (profile.freqs >= ULTRASONIC_START_HZ) & (profile.freqs <= min(48000, nyquist))
            if np.any(band):
                rel_peak_db = float(np.mean(profile.rel_p90_db[band]))
                abs_db = max(-145.0, float(np.mean(profile.p90_db[band])))
                is_empty = (rel_peak_db < ULTRASONIC_EMPTY_REL_PEAK_DB) and (abs_db <= ULTRASONIC_EMPTY_ABS_DB)
                return UltrasonicEvidence(rel_peak_db, abs_db, is_empty)
        return UltrasonicEvidence(None, None, False)


class InterpolationDetector:
    def detect(self, mono: np.ndarray, sr: int) -> InterpolationEvidence:
        frame_len = 8192
        num_frames = len(mono) // frame_len
        if num_frames < 4:
            return InterpolationEvidence(False, 0.0)

        frames = mono[: num_frames * frame_len].reshape(num_frames, frame_len)
        rms = np.sqrt(np.mean(frames ** 2, axis=1))
        active = frames[rms > 0.002]
        if len(active) < 3:
            return InterpolationEvidence(False, 0.0)

        if len(active) > 24:
            idx = np.linspace(0, len(active) - 1, 24, dtype=int)
            active = active[idx]

        win = np.hanning(frame_len - 2)
        min_bin = max(4, int(500.0 / (sr / (frame_len - 2))))
        normalized_spectra = []

        for seg in active:
            second_diff = np.abs(seg[2:] - 2.0 * seg[1:-1] + seg[:-2])
            second_diff = second_diff - np.mean(second_diff)
            spec = np.abs(np.fft.rfft(second_diff * win))[min_bin:]
            median = float(np.median(spec))
            if median > 1e-12:
                normalized_spectra.append(spec / median)

        if len(normalized_spectra) < 3:
            return InterpolationEvidence(False, 0.0)

        average_spectrum = np.mean(normalized_spectra, axis=0)
        peak_ratio = float(np.max(average_spectrum))
        threshold = 10.0 if sr > 48000 else 13.0
        return InterpolationEvidence(peak_ratio >= threshold, peak_ratio)
