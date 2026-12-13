from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .analyzers.bit_depth import BitDepthEvidence
from .analyzers.cliff import CliffEvidence
from .analyzers.jeita import JeitaClassification
from .analyzers.mdct import MdctEvidence
from .analyzers.spectrum import SpectrumProfile
from .analyzers.upsampling import InterpolationEvidence, UltrasonicEvidence
from .audio_io import AudioFormat


@dataclass(frozen=True)
class FileEvidence:
    audio: AudioFormat
    jeita: JeitaClassification
    bit_depth: BitDepthEvidence
    mdct: MdctEvidence
    spectrum: SpectrumProfile
    cliff: CliffEvidence
    ultrasonic: UltrasonicEvidence
    interpolation: InterpolationEvidence


@dataclass
class AnalysisResult:
    filepath: str
    filename: str
    is_analyzable_pcm: bool
    verdict: str
    confidence: str
    cutoff_summary: str
    mdct_summary: str
    badge_color: str
    factors: list[tuple[str, str]] = field(default_factory=list)
    info_rows: list[tuple[str, str]] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    sample_rate: int | None = None
    nyquist: float | None = None
    reported_bits: int | None = None
    active_bit_count: int | None = None
    cliff_freq: float | None = None
    peak_p90_db: float | None = None
    spec_segment: np.ndarray | None = None
    bit_ratios: np.ndarray | None = None
    freqs: np.ndarray | None = None
    p90_db: np.ndarray | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "filepath": self.filepath,
            "filename": self.filename,
            "is_analyzable_pcm": self.is_analyzable_pcm,
            "verdict": self.verdict,
            "confidence": self.confidence,
            "cutoff_summary": self.cutoff_summary,
            "mdct_summary": self.mdct_summary,
            "badge_color": self.badge_color,
            "factors": self.factors,
            "info_rows": self.info_rows,
            "metrics": self.metrics,
        }
        if self.is_analyzable_pcm:
            out.update({
                "sample_rate": self.sample_rate,
                "nyquist": self.nyquist,
                "reported_bits": self.reported_bits,
                "active_bit_count": self.active_bit_count,
                "cliff_freq": self.cliff_freq,
                "peak_p90_db": self.peak_p90_db,
            })
            if self.freqs is not None:
                out.update({
                    "spec_segment": self.spec_segment,
                    "bit_ratios": self.bit_ratios,
                    "freqs": self.freqs,
                    "p90_db": self.p90_db,
                })
        return out
