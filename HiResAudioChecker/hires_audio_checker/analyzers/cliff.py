from dataclasses import dataclass

import numpy as np

from .spectrum import SpectrumProfile

MIN_DROP_DB = 24.0                 # minimum drop to count as a cliff
MAX_POST_REL_PEAK_DB = -62.0       # energy above the cliff relative to the spectrum peak
POST_NOISE_FLOOR_MARGIN_DB = 6.0   # tolerance above the internal noise floor
POST_ABS_CEILING_DB = -95.0        # absolute energy ceiling above the cliff
SCAN_START_HZ = 10500
SCAN_END_MARGIN_HZ = 350


@dataclass
class CliffEvidence:
    detected: bool
    freq: float | None
    drop_db: float
    deepest_drop_db: float
    deepest_drop_freq: float | None

    @property
    def is_located(self) -> bool:
        return self.detected and self.freq is not None

    def is_at_or_below(self, limit_hz: float) -> bool:
        return self.is_located and self.freq <= limit_hz


class CliffDetector:
    def detect(self, profile: SpectrumProfile, nyquist: float) -> CliffEvidence:
        freqs = profile.freqs
        p90_smooth = profile.p90_smooth
        rel_p90_smooth = profile.rel_p90_smooth

        deepest_drop_db = 0.0
        deepest_drop_freq = None
        cliff_detected = False
        cliff_freq = None
        cliff_drop_db = 0.0

        candidate_indices = np.where((freqs >= SCAN_START_HZ) & (freqs <= nyquist - SCAN_END_MARGIN_HZ))[0]
        for idx in candidate_indices:
            fc = freqs[idx]
            pre_mask = (freqs >= fc - 1200) & (freqs <= fc - 300)
            post_local_mask = (freqs >= fc + 150) & (freqs <= min(fc + 900, nyquist))
            post_all_mask = (freqs >= fc + 250) & (freqs <= nyquist)
            if not np.any(pre_mask) or not np.any(post_local_mask) or not np.any(post_all_mask):
                continue

            pre_level = float(np.mean(p90_smooth[pre_mask]))
            post_local_level = float(np.mean(p90_smooth[post_local_mask]))
            post_all_rel_peak = float(np.mean(rel_p90_smooth[post_all_mask]))
            post_all_abs = max(-145.0, float(np.mean(p90_smooth[post_all_mask])))

            drop_db = pre_level - post_local_level
            if drop_db > deepest_drop_db:
                deepest_drop_db = drop_db
                deepest_drop_freq = float(fc)

            near_noise_floor = post_all_abs <= max(
                POST_ABS_CEILING_DB, profile.internal_noise_floor + POST_NOISE_FLOOR_MARGIN_DB
            )
            if (
                not cliff_detected
                and drop_db >= MIN_DROP_DB
                and post_all_rel_peak < MAX_POST_REL_PEAK_DB
                and near_noise_floor
            ):
                cliff_detected = True
                valley_indices = np.where((freqs >= fc) & (freqs <= min(fc + 1600, nyquist)))[0]
                if len(valley_indices) > 0:
                    rel_valley_idx = int(np.argmin(p90_smooth[valley_indices]))
                    valley_idx = int(valley_indices[rel_valley_idx])
                    valley_level = float(p90_smooth[valley_idx])
                    cliff_drop_db = max(drop_db, pre_level - valley_level)
                    half_level = 0.5 * (pre_level + valley_level)
                    cliff_freq = float(fc)
                    for k in range(valley_idx, max(int(idx) - 2, 0), -1):
                        if p90_smooth[k] >= half_level:
                            cliff_freq = float(freqs[k])
                            break
                else:
                    cliff_freq = float(fc)
                    cliff_drop_db = drop_db

        if cliff_detected and cliff_freq is not None:
            deepest_drop_db = max(deepest_drop_db, cliff_drop_db)
            deepest_drop_freq = cliff_freq

        return CliffEvidence(
            detected=cliff_detected,
            freq=cliff_freq,
            drop_db=cliff_drop_db,
            deepest_drop_db=deepest_drop_db,
            deepest_drop_freq=deepest_drop_freq,
        )
