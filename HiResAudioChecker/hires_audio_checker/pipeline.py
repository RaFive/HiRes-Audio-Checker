import os
from typing import Any

import numpy as np

from .analyzers.bit_depth import BitDepthAnalyzer
from .analyzers.cliff import CliffDetector
from .analyzers.jeita import JEITAClassifier, JeitaClassification
from .analyzers.mdct import MDCTAnalyzer
from .analyzers.spectrum import SpectrumProfiler
from .analyzers.upsampling import InterpolationDetector, UltrasonicAnalyzer
from .audio_io import AudioFormat, load_mono_signal, probe_audio_format, select_loudest_segment
from .constants import DSD_EXTENSIONS
from .decision import decide
from .models import AnalysisResult, FileEvidence
from .report import (
    build_dsd_result,
    build_info_rows,
    build_metrics_row,
    format_cutoff,
    format_mdct_summary,
)
from .resources import ResourceManager


class AnalysisPipeline:
    def __init__(self) -> None:
        self.jeita_classifier = JEITAClassifier()
        self.bit_depth_analyzer = BitDepthAnalyzer()
        self.mdct_analyzer = MDCTAnalyzer()
        self.spectrum_profiler = SpectrumProfiler()
        self.cliff_detector = CliffDetector()
        self.ultrasonic_analyzer = UltrasonicAnalyzer()
        self.interpolation_detector = InterpolationDetector()

    def analyze_file(self, filepath: str, include_plot_data: bool = True) -> AnalysisResult:
        extension = os.path.splitext(filepath)[1].lower()
        filename = os.path.basename(filepath)

        if extension in DSD_EXTENSIONS:
            return build_dsd_result(filepath, filename, extension)

        audio = probe_audio_format(filepath)
        jeita = self.jeita_classifier.classify(audio)
        mono = load_mono_signal(filepath)

        evidence = self._collect_evidence(filepath, mono, audio, jeita)
        decision = decide(evidence)

        spec_segment = None
        if include_plot_data:
            spec_segment = select_loudest_segment(mono, audio.sample_rate)

        cliff = evidence.cliff
        spectrum = evidence.spectrum
        result = AnalysisResult(
            filepath=filepath,
            filename=filename,
            is_analyzable_pcm=True,
            verdict=decision.verdict,
            confidence=decision.confidence,
            cutoff_summary=format_cutoff(evidence),
            mdct_summary=format_mdct_summary(evidence),
            badge_color=decision.badge_color,
            factors=decision.factors,
            info_rows=build_info_rows(evidence),
            metrics=build_metrics_row(filename, decision, evidence),
            sample_rate=audio.sample_rate,
            nyquist=audio.nyquist,
            reported_bits=audio.reported_bits,
            active_bit_count=evidence.bit_depth.active_bits,
            cliff_freq=cliff.freq if cliff.detected else None,
            peak_p90_db=spectrum.peak_p90_db,
            spec_segment=spec_segment,
            bit_ratios=evidence.bit_depth.bit_ratios if include_plot_data else None,
            freqs=spectrum.freqs if include_plot_data else None,
            p90_db=spectrum.p90_db if include_plot_data else None,
        )
        del mono
        return result

    def analyze_batch_item(self, filepath: str) -> dict[str, Any]:
        try:
            return self.analyze_file(filepath, include_plot_data=False).to_dict()
        finally:
            ResourceManager.release_memory()

    def _collect_evidence(
        self, filepath: str, mono: np.ndarray, audio: AudioFormat, jeita: JeitaClassification
    ) -> FileEvidence:
        bit_depth = self.bit_depth_analyzer.analyze(filepath, mono, audio)
        mdct = self.mdct_analyzer.analyze(mono, audio.sample_rate, audio.nyquist)
        spectrum = self.spectrum_profiler.profile(mono, audio.sample_rate, audio.nyquist)
        cliff = self.cliff_detector.detect(spectrum, audio.nyquist)
        ultrasonic = self.ultrasonic_analyzer.analyze(spectrum, audio.sample_rate, audio.nyquist)
        interpolation = self.interpolation_detector.detect(mono, audio.sample_rate)
        return FileEvidence(
            audio=audio,
            jeita=jeita,
            bit_depth=bit_depth,
            mdct=mdct,
            spectrum=spectrum,
            cliff=cliff,
            ultrasonic=ultrasonic,
            interpolation=interpolation,
        )


# module-level wrappers keep external scripts and ProcessPoolExecutor working
_DEFAULT_PIPELINE = AnalysisPipeline()


def analyze_audio_file(filepath: str, include_plot_data: bool = True) -> dict[str, Any]:
    return _DEFAULT_PIPELINE.analyze_file(filepath, include_plot_data=include_plot_data).to_dict()


def analyze_for_batch(filepath: str) -> dict[str, Any]:
    return _DEFAULT_PIPELINE.analyze_batch_item(filepath)
