from dataclasses import dataclass

import numpy as np
import soundfile as sf

from ..audio_io import AudioFormat

ACTIVE_BIT_RATIO_FLOOR = 0.0001        # minimum ratio for a bit to count as active
ANALYSIS_WINDOW_SAMPLES = 1_500_000    # loudest window used to count unique levels
ZERO_PADDED_MOD256_RATIO = 0.999       # lower 8 bits (almost) always zero -> zero-padded
SIXTEEN_BIT_LEVEL_LIMIT = 65536        # unique level count limit for 16-bit
MIN_SAMPLES_PER_CHANNEL_FOR_LEVELS = 250_000
QUIET_RMS_RANGE_DB = (-98.0, -82.0)    # quiet-segment RMS range typical of noise-shaped dither
DITHER_BUMP_MIN_DB = 18.0              # energy rise above 16 kHz considered dither


@dataclass
class BitDepthEvidence:
    active_bits: int
    unique_levels: int
    mod256_ratio: float
    left_justify_shifted: bool
    bit_ratios: np.ndarray
    is_upscaled_24: bool = False
    status_label: str = ""
    reason: str = ""
    confidence_boost: bool = False


class BitDepthAnalyzer:
    def analyze(self, filepath: str, mono: np.ndarray, audio: AudioFormat) -> BitDepthEvidence:
        reported_bits = audio.reported_bits

        if audio.is_lossy:
            return BitDepthEvidence(
                active_bits=0,
                unique_levels=0,
                mod256_ratio=0.0,
                left_justify_shifted=False,
                bit_ratios=np.zeros(min(reported_bits, 24), dtype=np.float64),
                status_label=f"N/A ({audio.format_name} lossy)",
            )
        if audio.is_float:
            return BitDepthEvidence(
                active_bits=32,
                unique_levels=0,
                mod256_ratio=0.0,
                left_justify_shifted=False,
                bit_ratios=np.full(24, 0.5),
                status_label="32-bit Float",
            )

        raw_i32, channels = self._read_int32_samples(filepath)
        raw_i32, left_justify_shifted = self._left_justify_24bit(raw_i32, reported_bits)
        bit_ratios = self._bit_ratios(raw_i32, min(reported_bits, 24))

        active_indices = np.where(bit_ratios > ACTIVE_BIT_RATIO_FLOOR)[0]
        active_bits = int(active_indices[-1] + 1) if len(active_indices) > 0 else 0

        def evidence(**fields) -> BitDepthEvidence:
            return BitDepthEvidence(
                left_justify_shifted=left_justify_shifted, bit_ratios=bit_ratios, **fields
            )

        if active_bits == 0:
            del raw_i32
            return evidence(
                active_bits=0,
                unique_levels=1,
                mod256_ratio=1.0,
                status_label=f"{reported_bits}-bit (0 active / silent)",
            )

        lsb_pct = bit_ratios[active_bits - 1] * 100.0
        if reported_bits <= 16:
            sub_16 = (raw_i32 >> 16)[:ANALYSIS_WINDOW_SAMPLES]
            unique_16 = int(len(np.unique(sub_16)))
            del sub_16, raw_i32
            return evidence(
                active_bits=active_bits,
                unique_levels=unique_16,
                mod256_ratio=1.0,
                status_label=f"{reported_bits}-bit ({active_bits}-bit active, LSB {lsb_pct:.1f}%)",
            )

        samples_24 = raw_i32 >> 8
        del raw_i32
        window = self._loudest_window(samples_24)
        unique_levels = int(len(np.unique(window)))
        mod256_ratio = float(np.mean((window % 256) == 0))
        window_len = len(window)
        del window, samples_24

        if active_bits <= 16 or mod256_ratio >= ZERO_PADDED_MOD256_RATIO:
            return evidence(
                active_bits=active_bits,
                unique_levels=unique_levels,
                mod256_ratio=mod256_ratio,
                is_upscaled_24=True,
                status_label=f"24-bit ({active_bits}-bit active, zero-padded)",
                reason=f"Only {active_bits}/24 bits active (lower 8 bits are zero)",
                confidence_boost=True,
            )

        min_samples_needed = MIN_SAMPLES_PER_CHANNEL_FOR_LEVELS * channels
        if window_len >= min_samples_needed and unique_levels <= SIXTEEN_BIT_LEVEL_LIMIT:
            return evidence(
                active_bits=16,
                unique_levels=unique_levels,
                mod256_ratio=mod256_ratio,
                is_upscaled_24=True,
                status_label=f"24-bit (limited to {unique_levels:,} levels, ≤ 16-bit)",
                reason=f"Only {unique_levels:,} unique levels (16-bit quantization limit)",
                confidence_boost=True,
            )

        quiet_rms_db, dither_bump_db = self._measure_quiet_segment_dither(mono, audio.sample_rate)
        if (QUIET_RMS_RANGE_DB[0] <= quiet_rms_db <= QUIET_RMS_RANGE_DB[1]) and (
            dither_bump_db >= DITHER_BUMP_MIN_DB
        ):
            return evidence(
                active_bits=active_bits,
                unique_levels=unique_levels,
                mod256_ratio=mod256_ratio,
                is_upscaled_24=True,
                status_label=f"24-bit (noise-shaped dither +{dither_bump_db:.1f} dB)",
                reason=f"Quiet-segment noise rise of +{dither_bump_db:.1f} dB above 16 kHz ({quiet_rms_db:.1f} dBFS)",
            )

        return evidence(
            active_bits=active_bits,
            unique_levels=unique_levels,
            mod256_ratio=mod256_ratio,
            status_label=f"24-bit ({active_bits}-bit active, LSB {lsb_pct:.1f}%)",
        )

    @staticmethod
    def _read_int32_samples(filepath: str) -> tuple[np.ndarray, int]:
        data_int32, _ = sf.read(filepath, dtype="int32", always_2d=True)
        return data_int32.ravel(), data_int32.shape[1]

    @staticmethod
    def _left_justify_24bit(raw_i32: np.ndarray, reported_bits: int) -> tuple[np.ndarray, bool]:
        if reported_bits != 24:
            return raw_i32, False
        non_zero = raw_i32[raw_i32 != 0][:65536]
        shifted = False
        if len(non_zero) > 0 and not np.all((non_zero & 0xFF) == 0):
            is_sign_ext_24 = np.all(((non_zero >> 23) == 0) | ((non_zero >> 23) == -1))
            if is_sign_ext_24:
                raw_i32 = raw_i32 << 8
                shifted = True
        del non_zero
        return raw_i32, shifted

    @staticmethod
    def _bit_ratios(raw_i32: np.ndarray, inspect_bits: int) -> np.ndarray:
        u32_samples = raw_i32.view(np.uint32)
        ratios = np.array(
            [float(np.mean((u32_samples >> (31 - b)) & 1)) for b in range(inspect_bits)]
        )
        del u32_samples
        return ratios

    @staticmethod
    def _loudest_window(samples_24: np.ndarray) -> np.ndarray:
        win_samples = ANALYSIS_WINDOW_SAMPLES
        if len(samples_24) <= win_samples:
            return samples_24
        step = win_samples // 2
        best_start = 0
        best_energy = -1.0
        for s in range(0, len(samples_24) - win_samples + 1, step):
            chunk = samples_24[s : s + win_samples : 16].astype(np.float64)
            energy = float(np.mean(chunk * chunk))
            if energy > best_energy:
                best_energy = energy
                best_start = s
        return samples_24[best_start : best_start + win_samples]

    @staticmethod
    def _measure_quiet_segment_dither(mono: np.ndarray, sample_rate: int) -> tuple[float, float]:
        block_len = max(512, int(sample_rate * 0.1))
        num_blocks = len(mono) // block_len
        quiet_rms_db = -145.0
        dither_bump_db = 0.0

        if num_blocks >= 10:
            blocks = mono[: num_blocks * block_len].reshape(num_blocks, block_len)
            rms_blocks = np.sqrt(np.mean(blocks ** 2, axis=1))
            non_silent = rms_blocks > 1e-8
            if np.sum(non_silent) >= 5:
                valid_blocks = blocks[non_silent]
                valid_rms = rms_blocks[non_silent]
                quietest_idx = int(np.argmin(valid_rms))
                quiet_rms_db = float(20.0 * np.log10(np.percentile(valid_rms, 10) + 1e-15))

                quiet_block = valid_blocks[quietest_idx]
                spectrum = np.abs(np.fft.rfft(quiet_block * np.hanning(len(quiet_block)))) + 1e-15
                freqs = np.fft.rfftfreq(len(quiet_block), d=1.0 / sample_rate)
                mid_band = (freqs >= 1000) & (freqs <= 10000)
                high_band = (freqs >= 16000) & (freqs <= min(22000, sample_rate / 2.0))
                if np.any(mid_band) and np.any(high_band):
                    dither_bump_db = float(
                        20.0 * np.log10(np.mean(spectrum[high_band]) / np.mean(spectrum[mid_band]))
                    )

        return quiet_rms_db, dither_bump_db
