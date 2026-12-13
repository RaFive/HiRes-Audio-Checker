from dataclasses import dataclass

import numpy as np
from scipy import signal

ACTIVE_FRAME_FLOOR_DB = -110.0   # frames below this level are treated as silent and ignored
NOISE_FLOOR_MIN_DB = -145.0
SPARSE_HF_REL_PEAK_DB = -88.0    # energy above 10 kHz relative to the peak: below this -> sparse
SPARSE_HF_MEAN_DB = -128.0
SMOOTHING_WIDTH_HZ = 180.0


@dataclass
class SpectrumProfile:
    freqs: np.ndarray
    p90_db: np.ndarray
    p90_smooth: np.ndarray
    rel_p90_db: np.ndarray
    rel_p90_smooth: np.ndarray
    peak_p90_db: float
    hf_mean_db: float
    hf_rel_peak: float
    internal_noise_floor: float
    is_sparse_hf: bool


class SpectrumProfiler:
    def profile(self, mono: np.ndarray, sr: int, nyquist: float) -> SpectrumProfile:
        nperseg = 8192 if sr <= 48000 else 16384
        nperseg = min(nperseg, len(mono))
        win = signal.get_window("hann", nperseg)
        win_scale = 2.0 / np.sum(win)

        freqs, _, zxx = signal.stft(
            mono,
            fs=sr,
            window=win,
            nperseg=nperseg,
            noverlap=nperseg // 2,
            boundary=None,
        )
        mag_db = np.abs(zxx)
        del zxx
        mag_db *= win_scale
        np.add(mag_db, 1e-15, out=mag_db)
        np.log10(mag_db, out=mag_db)
        mag_db *= 20.0

        frame_p90 = np.percentile(mag_db, 90, axis=0)
        active_frame_mask = frame_p90 > ACTIVE_FRAME_FLOOR_DB
        if np.any(active_frame_mask):
            p90_db = np.percentile(mag_db[:, active_frame_mask], 90, axis=1)
        else:
            p90_db = np.percentile(mag_db, 90, axis=1)

        hf_ref_mask = (freqs >= 10000) & (freqs <= min(18000, nyquist))
        if np.any(hf_ref_mask):
            hf_mean_db = float(np.mean(p90_db[hf_ref_mask]))
            internal_noise_floor = max(
                NOISE_FLOOR_MIN_DB, float(np.percentile(np.mean(mag_db[hf_ref_mask, :], axis=0), 10))
            )
        else:
            hf_mean_db = -140.0
            internal_noise_floor = NOISE_FLOOR_MIN_DB

        del mag_db, frame_p90, active_frame_mask

        peak_p90_db = float(np.max(p90_db))
        rel_p90_db = p90_db - peak_p90_db
        hf_rel_peak = (hf_mean_db - peak_p90_db) if np.any(hf_ref_mask) else -140.0

        df = freqs[1] - freqs[0]
        smooth_bins = max(3, int(round(SMOOTHING_WIDTH_HZ / df)))
        kernel = np.ones(smooth_bins) / smooth_bins
        p90_smooth = np.convolve(p90_db, kernel, mode="same")
        rel_p90_smooth = p90_smooth - peak_p90_db

        return SpectrumProfile(
            freqs=freqs,
            p90_db=p90_db,
            p90_smooth=p90_smooth,
            rel_p90_db=rel_p90_db,
            rel_p90_smooth=rel_p90_smooth,
            peak_p90_db=peak_p90_db,
            hf_mean_db=hf_mean_db,
            hf_rel_peak=hf_rel_peak,
            internal_noise_floor=internal_noise_floor,
            is_sparse_hf=(hf_rel_peak < SPARSE_HF_REL_PEAK_DB) or (hf_mean_db < SPARSE_HF_MEAN_DB),
        )
