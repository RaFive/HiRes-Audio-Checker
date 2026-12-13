from dataclasses import dataclass
from functools import lru_cache
from typing import NamedTuple

import numpy as np
from scipy import signal

NUM_SEGMENTS = 4                 # track split into 4 quarters for the phase consensus test
MIN_CONTRAST_DENOMINATOR = 0.004  # floor for the phase contrast denominator (%)
SEGMENT_PEAK_MIN_PCT = 0.025      # per-quarter peak threshold (%)
SEGMENT_CONTRAST_MIN = 1.8        # per-quarter contrast threshold


class BankScore(NamedTuple):
    hole_pct: float
    phase_contrast: float
    consensus_count: int


NO_EVIDENCE = BankScore(0.0, 1.0, 0)


@dataclass
class MdctEvidence:
    is_lossy_artifact: bool
    best_hole: float
    best_contrast: float
    best_consensus: int
    best_label: str
    summary: str
    hole_pct_2048kbd: float
    hole_pct_2048sine: float
    hole_pct_1152sine: float


class MDCTAnalyzer:
    BANKS: tuple[tuple[int, str, str], ...] = (
        (2048, "kbd", "AAC-KBD"),
        (2048, "sine", "AAC/Vorbis-Sine"),
        (1152, "sine", "MP3-Sine"),
    )

    # "MDCT block trace" decision rule (calibrated in v0.15)
    KBD_HOLE_MIN = 0.055
    KBD_CONTRAST_MIN = 2.2
    CONSENSUS_HOLE_MIN = 0.032
    CONSENSUS_CONTRAST_MIN = 2.0
    PLAIN_HOLE_MIN = 0.028
    PLAIN_CONTRAST_MIN = 1.3
    STRONG_HOLE_MIN = 0.12

    def analyze(self, mono: np.ndarray, sr: int, nyquist: float) -> MdctEvidence:
        best_hole = 0.0
        best_contrast = 1.0
        best_consensus = 0
        best_label = "Normal"
        bank_holes: dict[str, float] = {}

        for two_n, window_type, label in self.BANKS:
            score = self._evaluate_bank(mono, sr, nyquist, two_n, window_type)
            bank_holes[label] = score.hole_pct
            candidate_rank = score.hole_pct * (1.25 if score.consensus_count >= 2 else 1.0)
            best_rank = best_hole * (1.25 if best_consensus >= 2 else 1.0)
            if candidate_rank > best_rank:
                best_hole = score.hole_pct
                best_contrast = score.phase_contrast
                best_consensus = score.consensus_count
                best_label = label

        kbd_hole = bank_holes.get("AAC-KBD", 0.0)
        is_lossy_artifact = (
            (kbd_hole >= self.KBD_HOLE_MIN and best_contrast >= self.KBD_CONTRAST_MIN)
            or (
                best_hole >= self.CONSENSUS_HOLE_MIN
                and best_contrast >= self.CONSENSUS_CONTRAST_MIN
                and best_consensus >= 2
            )
            or (best_hole >= self.PLAIN_HOLE_MIN and best_contrast >= self.PLAIN_CONTRAST_MIN)
            or (best_hole >= self.STRONG_HOLE_MIN and best_consensus >= 2)
        )
        # Guard against contrast-denominator inflation on silence-gated stems with 0/4 segment agreement
        if best_consensus == 0 and best_hole < 0.5:
            is_lossy_artifact = False

        return MdctEvidence(
            is_lossy_artifact=is_lossy_artifact,
            best_hole=best_hole,
            best_contrast=best_contrast,
            best_consensus=best_consensus,
            best_label=best_label,
            summary=f"{best_label}, {best_consensus}/{NUM_SEGMENTS} segments",
            hole_pct_2048kbd=bank_holes.get("AAC-KBD", 0.0),
            hole_pct_2048sine=bank_holes.get("AAC/Vorbis-Sine", 0.0),
            hole_pct_1152sine=bank_holes.get("MP3-Sine", 0.0),
        )

    @staticmethod
    @lru_cache(maxsize=8)
    def _get_basis(two_n: int, window_type: str) -> tuple[np.ndarray, np.ndarray]:
        n = two_n // 2
        idx_n = np.arange(two_n, dtype=np.float64)[:, None]
        idx_k = np.arange(n, dtype=np.float64)[None, :]

        if window_type == "kbd":
            kaiser = signal.windows.kaiser(n + 1, beta=np.pi * 4.0)
            csum = np.cumsum(kaiser)
            denom = float(csum[-1])
            left = np.sqrt(csum[:n] / denom)
            right = np.sqrt(np.maximum(0.0, denom - csum[:n]) / denom)
            win = np.concatenate([left, right])
        else:
            win = np.sin((np.pi / two_n) * (idx_n[:, 0] + 0.5))

        basis = np.cos((np.pi / n) * (idx_n + 0.5 + n / 2.0) * (idx_k + 0.5)) * (2.0 / n)
        return win, basis

    def _evaluate_bank(
        self, mono: np.ndarray, sr: int, nyquist: float, two_n: int, window_type: str
    ) -> BankScore:
        n = two_n // 2
        if len(mono) < two_n * 12 or nyquist <= 12000:
            return NO_EVIDENCE

        win, basis = self._get_basis(two_n, window_type)
        mdct_freqs = (np.arange(n) + 0.5) * (sr / two_n)
        hf_mask = (mdct_freqs >= 10000) & (mdct_freqs <= min(20000, nyquist - 500))
        mid_mask = (mdct_freqs >= 2000) & (mdct_freqs <= 8000)
        if not np.any(hf_mask) or not np.any(mid_mask):
            return NO_EVIDENCE

        offsets = self._candidate_offsets(two_n)
        segment_scores = np.zeros((NUM_SEGMENTS, len(offsets)), dtype=np.float64)
        global_scores = np.zeros(len(offsets), dtype=np.float64)
        valid_offsets = 0

        for offset_idx, offset in enumerate(offsets):
            scored = self._score_offset(mono[offset:], two_n, win, basis, hf_mask, mid_mask)
            if scored is None:
                continue
            valid_offsets += 1
            global_scores[offset_idx], segment_scores[:, offset_idx] = scored

        if valid_offsets == 0:
            return NO_EVIDENCE

        peak_hole = float(np.max(global_scores))
        median_hole = float(np.median(global_scores))
        phase_contrast = peak_hole / max(median_hole, MIN_CONTRAST_DENOMINATOR)
        consensus_count = self._count_consensus(segment_scores, int(np.argmax(global_scores)))
        return BankScore(peak_hole, phase_contrast, consensus_count)

    @staticmethod
    def _candidate_offsets(two_n: int) -> list[int]:
        n = two_n // 2
        grid_offsets = [i * max(32, n // 16) for i in range(16)]
        if two_n == 2048:
            encoder_offsets = [0, 448, 512, 960]
        else:
            encoder_offsets = [0, 48, 96, 144, 528]
        return sorted({off % n for off in (grid_offsets + encoder_offsets)})

    @staticmethod
    def _score_offset(
        signal_from_offset: np.ndarray,
        two_n: int,
        win: np.ndarray,
        basis: np.ndarray,
        hf_mask: np.ndarray,
        mid_mask: np.ndarray,
    ) -> tuple[float, np.ndarray] | None:
        num_blocks = len(signal_from_offset) // two_n
        if num_blocks < 8:
            return None

        all_frames = signal_from_offset[: num_blocks * two_n].reshape(num_blocks, two_n)
        quarter_blocks = np.array_split(all_frames, NUM_SEGMENTS, axis=0)

        selected_quarters = []
        total_selected = 0
        for quarter in quarter_blocks:
            if len(quarter) == 0:
                selected_quarters.append(np.empty((0, two_n), dtype=np.float64))
                continue
            quarter_rms = np.sqrt(np.mean(quarter ** 2, axis=1))
            loud = quarter[quarter_rms > 0.0005]
            if len(loud) > 30:
                stride = len(loud) // 30
                loud = loud[::stride][:30]
            selected_quarters.append(loud)
            total_selected += len(loud)

        if total_selected < 8:
            return None

        loud_frames = np.vstack([q for q in selected_quarters if len(q) > 0])
        coeffs = np.abs((loud_frames * win[None, :]) @ basis)

        mid_reference = np.percentile(coeffs[:, mid_mask], 75, axis=1, keepdims=True)
        relative_threshold = np.maximum(1e-9, mid_reference * 2e-6)
        zero_matrix = coeffs[:, hf_mask] < relative_threshold

        global_score = float(np.mean(zero_matrix) * 100.0)
        per_quarter = np.zeros(NUM_SEGMENTS, dtype=np.float64)
        cursor = 0
        for quarter_idx, quarter_frames in enumerate(selected_quarters):
            count = len(quarter_frames)
            if count >= 2:
                per_quarter[quarter_idx] = float(np.mean(zero_matrix[cursor : cursor + count]) * 100.0)
            cursor += count
        return global_score, per_quarter

    @staticmethod
    def _count_consensus(segment_scores: np.ndarray, best_global_idx: int) -> int:
        num_offsets = segment_scores.shape[1]
        consensus = 0
        for row in segment_scores:
            best_idx = int(np.argmax(row))
            peak = float(row[best_idx])
            median = float(np.median(row))
            if peak >= SEGMENT_PEAK_MIN_PCT and (peak / max(median, MIN_CONTRAST_DENOMINATOR)) >= SEGMENT_CONTRAST_MIN:
                gap = abs(best_idx - best_global_idx)
                if gap <= 1 or gap >= num_offsets - 1:
                    consensus += 1
        return consensus