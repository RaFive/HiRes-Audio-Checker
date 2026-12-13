from .constants import CSV_COLUMNS
from .decision import Decision
from .labels import BadgeColor, Confidence, FactorMark, InfoLabel, JeitaCategory, Verdict
from .models import AnalysisResult, FileEvidence


def format_cutoff(evidence: FileEvidence) -> str:
    cliff = evidence.cliff
    return f"{cliff.freq/1000:.2f} kHz" if (cliff.detected and cliff.freq) else "None"


def format_mdct_summary(evidence: FileEvidence) -> str:
    return f"{evidence.mdct.best_hole:.2f}%"


def build_info_rows(evidence: FileEvidence) -> list[tuple[str, str]]:
    audio, mdct, cliff = evidence.audio, evidence.mdct, evidence.cliff
    ultrasonic, interpolation = evidence.ultrasonic, evidence.interpolation

    if cliff.deepest_drop_freq:
        drop_text = f"{cliff.deepest_drop_db:.1f} dB @ {cliff.deepest_drop_freq/1000:.2f} kHz"
    else:
        drop_text = "-"

    mdct_state = "Lossy" if mdct.is_lossy_artifact else "Normal"
    mdct_text = f"{mdct.best_hole:.2f}% ({mdct.summary}) [{mdct_state}]"
    interp_state = "Detected" if interpolation.detected else "Normal"
    interp_text = f"{interpolation.peak_ratio:.1f}x ({interp_state})"
    if ultrasonic.rel_peak_db is not None:
        ultrasonic_text = f"{ultrasonic.rel_peak_db:.1f} dB ({ultrasonic.abs_db:.1f} dBFS)"
    else:
        ultrasonic_text = "N/A (Nyquist ≤ 24 kHz)"

    return [
        (InfoLabel.FORMAT, f"{audio.format_name} ({audio.subtype})"),
        (InfoLabel.SAMPLE_RATE, f"{audio.sample_rate} Hz (Nyquist {audio.nyquist/1000:.2f} kHz)"),
        (InfoLabel.BIT_DEPTH, evidence.bit_depth.status_label),
        (InfoLabel.DURATION, f"{audio.duration:.1f} s / {audio.channels} ch"),
        (InfoLabel.JEITA, evidence.jeita.label),
        (InfoLabel.CUTOFF, format_cutoff(evidence)),
        (InfoLabel.DEEPEST_DROP, drop_text),
        (InfoLabel.MDCT, mdct_text),
        (InfoLabel.INTERPOLATION, interp_text),
        (InfoLabel.ULTRASONIC, ultrasonic_text),
    ]


def build_metrics_row(filename: str, decision: Decision, evidence: FileEvidence) -> dict:
    audio, bits, mdct = evidence.audio, evidence.bit_depth, evidence.mdct
    spectrum, cliff = evidence.spectrum, evidence.cliff
    ultrasonic, interpolation = evidence.ultrasonic, evidence.interpolation
    cliff_visible = cliff.detected and cliff.freq

    return {
        "filename": filename,
        "verdict": decision.verdict,
        "confidence": decision.confidence,
        "hole_pct_2048kbd": round(mdct.hole_pct_2048kbd, 4),
        "hole_pct_2048sine": round(mdct.hole_pct_2048sine, 4),
        "hole_pct_1152sine": round(mdct.hole_pct_1152sine, 4),
        "best_consensus": mdct.best_consensus,
        "best_contrast": round(mdct.best_contrast, 4),
        "best_label": mdct.best_label,
        "hf_rel_peak": round(spectrum.hf_rel_peak, 4),
        "hf_mean_db": round(spectrum.hf_mean_db, 4),
        "is_sparse_hf": int(spectrum.is_sparse_hf),
        "cliff_freq_khz": round(cliff.freq / 1000.0, 4) if cliff_visible else "",
        "cliff_drop_db": round(cliff.deepest_drop_db, 4) if cliff.deepest_drop_freq else "",
        "deepest_drop_freq_khz": round(cliff.deepest_drop_freq / 1000.0, 4) if cliff.deepest_drop_freq else "",
        "cliff_detected": int(cliff.detected),
        "interp_ratio": round(interpolation.peak_ratio, 4),
        "interp_detected": int(interpolation.detected),
        "active_bits": bits.active_bits,
        "unique_levels": bits.unique_levels,
        "mod256_ratio": round(bits.mod256_ratio, 6),
        "left_justify_shifted": int(bits.left_justify_shifted),
        "ext_26k_rel_peak": round(ultrasonic.rel_peak_db, 4) if ultrasonic.rel_peak_db is not None else "",
        "ext_26k_abs": round(ultrasonic.abs_db, 4) if ultrasonic.abs_db is not None else "",
        "is_ultrasonic_empty": int(ultrasonic.is_empty) if audio.sample_rate > 48000 else "",
        "jeita_code": evidence.jeita.category,
        "sample_rate": audio.sample_rate,
        "reported_bits": audio.reported_bits,
        "duration_s": round(audio.duration, 3),
        "ground_truth": "",
    }


def build_dsd_result(filepath: str, filename: str, extension: str) -> AnalysisResult:
    label = extension.upper()
    metrics = {column: "" for column in CSV_COLUMNS}
    metrics.update({
        "filename": filename,
        "verdict": Verdict.NON_PCM_DSD,
        "confidence": Confidence.HIGH,
        "active_bits": 1,
        "jeita_code": JeitaCategory.NON_PCM,
        "reported_bits": 1,
    })
    return AnalysisResult(
        filepath=filepath,
        filename=filename,
        is_analyzable_pcm=False,
        verdict=Verdict.NON_PCM_DSD,
        confidence=Confidence.HIGH,
        cutoff_summary="-",
        mdct_summary="-",
        badge_color=BadgeColor.NEUTRAL,
        factors=[
            (FactorMark.WARNING, f"DSD file format ({label}), not linear PCM"),
            (FactorMark.INFO, "The JEITA matrix only defines linear PCM"),
            (FactorMark.INFO, f"Confidence: {Confidence.HIGH}"),
        ],
        info_rows=[
            (InfoLabel.FORMAT, f"DSD ({label})"),
            (InfoLabel.SAMPLE_RATE, "-"),
            (InfoLabel.BIT_DEPTH, "1-bit DSD"),
            (InfoLabel.DURATION, "-"),
            (InfoLabel.JEITA, "Not defined"),
            (InfoLabel.CUTOFF, "-"),
            (InfoLabel.DEEPEST_DROP, "-"),
            (InfoLabel.MDCT, "-"),
            (InfoLabel.INTERPOLATION, "-"),
            (InfoLabel.ULTRASONIC, "-"),
        ],
        metrics=metrics,
    )
