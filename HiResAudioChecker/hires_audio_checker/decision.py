from dataclasses import dataclass, field

from .labels import BadgeColor, Confidence, FactorMark, JeitaCategory, Verdict
from .models import FileEvidence

# Cutoff limits (Hz) that indicate a lossy or narrower-band source
CD_LOSSY_CUTOFF_HZ = 20_300          # 44.1 kHz container
CD_48K_BANDWIDTH_CUTOFF_HZ = 22_200  # 48 kHz container holding a 44.1 kHz source
HIRES_LOW_SOURCE_CUTOFF_HZ = 24_300  # container above 48 kHz

Factor = tuple[str, str]


@dataclass
class Decision:
    verdict: str
    confidence: str
    badge_color: str
    factors: list[Factor] = field(default_factory=list)


def decide(evidence: FileEvidence) -> Decision:
    category = evidence.jeita.category
    if evidence.audio.is_lossy:
        return _decide_lossy_format(evidence)
    if category == JeitaCategory.SUB_CD:
        return _decide_sub_cd(evidence)
    if category == JeitaCategory.CD_SPEC:
        return _decide_cd_spec(evidence)
    if category == JeitaCategory.HIRES_SPEC:
        return _decide_hires_spec(evidence)
    return _decide_other_pcm(evidence)


def _confidence_factor(confidence: str) -> Factor:
    return (FactorMark.INFO, f"Confidence: {confidence}")


def _mdct_factor(evidence: FileEvidence) -> Factor:
    mdct = evidence.mdct
    return (FactorMark.WARNING, f"MDCT quantization holes {mdct.best_hole:.2f}% ({mdct.summary})")


def _active_bits_factor(evidence: FileEvidence, fully_used: bool = False) -> Factor:
    bits = evidence.bit_depth
    usage = "fully used" if fully_used else "used"
    return (
        FactorMark.POSITIVE,
        f"Active bits: {bits.active_bits}/{evidence.audio.reported_bits}-bit {usage}",
    )


def _decide_lossy_format(evidence: FileEvidence) -> Decision:
    audio, cliff, mdct = evidence.audio, evidence.cliff, evidence.mdct
    factors: list[Factor] = [(FactorMark.NEGATIVE, f"Format {audio.format_name} (lossy compression)")]
    if cliff.is_located:
        factors.append((FactorMark.WARNING, f"Spectrum cutoff at {cliff.freq/1000:.2f} kHz"))
    if mdct.is_lossy_artifact:
        factors.append(_mdct_factor(evidence))
    factors.append(_confidence_factor(Confidence.HIGH))
    return Decision(Verdict.LOSSY, Confidence.HIGH, BadgeColor.FAIL, factors)


def _decide_sub_cd(evidence: FileEvidence) -> Decision:
    audio = evidence.audio
    factors: list[Factor] = [
        (FactorMark.NEGATIVE, f"Specification {audio.sample_rate/1000:.1f} kHz / {audio.reported_bits}-bit (below CD)"),
        _confidence_factor(Confidence.HIGH),
    ]
    return Decision(Verdict.LOSSLESS_SUB_CD, Confidence.HIGH, BadgeColor.NEUTRAL, factors)


def _decide_cd_spec(evidence: FileEvidence) -> Decision:
    audio, cliff, mdct = evidence.audio, evidence.cliff, evidence.mdct
    sr = audio.sample_rate
    lossy_cutoff = cliff.is_at_or_below(CD_LOSSY_CUTOFF_HZ)
    bandwidth_48k = sr == 48000 and cliff.is_at_or_below(CD_48K_BANDWIDTH_CUTOFF_HZ)
    factors: list[Factor] = []

    if lossy_cutoff or mdct.is_lossy_artifact:
        factors.append((FactorMark.POSITIVE, f"Container {sr/1000:.1f} kHz / 16-bit PCM"))
        if lossy_cutoff:
            factors.append((FactorMark.WARNING, f"Sharp cutoff at {cliff.freq/1000:.2f} kHz (lossy indication)"))
        elif bandwidth_48k:
            factors.append((
                FactorMark.WARNING,
                f"Bandwidth ends at {cliff.freq/1000:.2f} kHz (below the 44.1 kHz Nyquist)",
            ))
        if mdct.is_lossy_artifact:
            factors.append(_mdct_factor(evidence))

        if evidence.spectrum.is_sparse_hf and not mdct.is_lossy_artifact:
            factors.append((FactorMark.INFO, "Very low energy above 10 kHz (typical of vocals/stems)"))
            confidence = Confidence.LOW_MEDIUM
        elif lossy_cutoff and not mdct.is_lossy_artifact:
            confidence = Confidence.MEDIUM
            factors.append((
                FactorMark.INFO,
                "No MDCT block traces (may also come from a mastering low-pass)",
            ))
        else:
            confidence = Confidence.HIGH if ((lossy_cutoff or bandwidth_48k) and mdct.is_lossy_artifact) else Confidence.MEDIUM_HIGH
        factors.append(_confidence_factor(confidence))
        return Decision(Verdict.UPSAMPLING, confidence, BadgeColor.SUSPECT, factors)

    factors.append((FactorMark.POSITIVE, f"JEITA: {sr/1000:.1f} kHz / 16-bit PCM (CD Spec)"))
    if not audio.is_float:
        factors.append(_active_bits_factor(evidence))
    if bandwidth_48k:
        factors.append((
            FactorMark.INFO,
            f"Bandwidth ends at {cliff.freq/1000:.2f} kHz (below the 44.1 kHz Nyquist)",
        ))
    elif cliff.is_located:
        factors.append((
            FactorMark.INFO,
            f"Spectrum cutoff at {cliff.freq/1000:.2f} kHz (above lossy threshold)",
        ))
    else:
        factors.append((FactorMark.POSITIVE, f"Spectrum intact up to {audio.nyquist/1000:.2f} kHz"))
    factors.append(_confidence_factor(Confidence.HIGH))
    return Decision(Verdict.CD_QUALITY, Confidence.HIGH, BadgeColor.CD, factors)


def _decide_hires_spec(evidence: FileEvidence) -> Decision:
    audio, cliff, mdct = evidence.audio, evidence.cliff, evidence.mdct
    bits, ultrasonic, interpolation = evidence.bit_depth, evidence.ultrasonic, evidence.interpolation
    sr = audio.sample_rate
    jeita_label = evidence.jeita.label

    reasons: list[str] = []
    cliff_triggered = False
    if mdct.is_lossy_artifact:
        reasons.append(f"MDCT quantization holes {mdct.best_hole:.2f}% ({mdct.summary})")
    if sr > 48000 and cliff.is_at_or_below(HIRES_LOW_SOURCE_CUTOFF_HZ):
        cliff_triggered = True
        reasons.append(f"Sharp cutoff at {cliff.freq/1000:.2f} kHz (lower-rate source limit)")
    elif sr == 48000 and cliff.is_at_or_below(CD_48K_BANDWIDTH_CUTOFF_HZ):
        cliff_triggered = True
        reasons.append(f"Sharp cutoff at {cliff.freq/1000:.2f} kHz (44.1 kHz Nyquist limit)")
    elif sr == 44100 and cliff.is_at_or_below(CD_LOSSY_CUTOFF_HZ):
        cliff_triggered = True
        reasons.append(f"Sharp cutoff at {cliff.freq/1000:.2f} kHz (lossy source indication)")

    has_interpolation = interpolation.detected and sr > 44100
    if has_interpolation:
        reasons.append(f"Periodic interpolation peaks detected (ratio {interpolation.peak_ratio:.1f}x)")

    factors: list[Factor] = []
    if mdct.is_lossy_artifact or cliff_triggered or has_interpolation:
        factors.append((FactorMark.POSITIVE, jeita_label))
        for reason in reasons[:2]:
            factors.append((FactorMark.WARNING, reason))
        cliff_only = (
            cliff_triggered and not mdct.is_lossy_artifact and not has_interpolation and not bits.is_upscaled_24
        )
        if bits.is_upscaled_24:
            factors.append((FactorMark.WARNING, bits.reason))
            confidence = Confidence.HIGH
        elif cliff_only:
            factors.append(_active_bits_factor(evidence))
            confidence = Confidence.MEDIUM
            factors.append((
                FactorMark.INFO,
                "No MDCT/interpolation traces (may also come from a mastering low-pass)",
            ))
        else:
            factors.append(_active_bits_factor(evidence))
            confidence = Confidence.HIGH if len(reasons) > 1 else Confidence.MEDIUM_HIGH
        factors.append(_confidence_factor(confidence))
        return Decision(Verdict.UPSAMPLING, confidence, BadgeColor.SUSPECT, factors)

    if bits.is_upscaled_24 and sr <= 48000:
        confidence = Confidence.HIGH if bits.confidence_boost else Confidence.MEDIUM
        factors = [
            (FactorMark.POSITIVE, f"Container {sr/1000:.1f} kHz / {audio.reported_bits}-bit PCM"),
            (FactorMark.WARNING, bits.reason),
            (FactorMark.POSITIVE, "Spectrum not truncated"),
            _confidence_factor(confidence),
        ]
        return Decision(Verdict.CD_QUALITY_UPSCALED, confidence, BadgeColor.CD, factors)

    if bits.is_upscaled_24 and sr > 48000:
        band_note = (
            "Band above 26 kHz tapers off empty"
            if ultrasonic.is_empty
            else "Frequencies continue beyond 24 kHz"
        )
        factors = [
            (FactorMark.POSITIVE, f"JEITA: sample rate {sr/1000:.1f} kHz > 48 kHz"),
            (FactorMark.WARNING, bits.reason),
            (FactorMark.POSITIVE, band_note),
            _confidence_factor(Confidence.MEDIUM),
        ]
        return Decision(Verdict.HIRES_16BIT_UPSCALED, Confidence.MEDIUM, BadgeColor.HIRES_QUALIFIED, factors)

    if sr > 48000 and ultrasonic.is_empty:
        factors = [
            (FactorMark.POSITIVE, jeita_label),
            _active_bits_factor(evidence, fully_used=True),
            (
                FactorMark.INFO,
                f"Band above 26 kHz tapers off empty ({ultrasonic.rel_peak_db:.1f} dB) without a brickwall cliff",
            ),
            (FactorMark.INFO, "Confidence: Low-Medium (band-limited recording / clean upsample)"),
        ]
        return Decision(Verdict.HIRES_BAND_LIMITED, Confidence.LOW_MEDIUM, BadgeColor.HIRES_QUALIFIED, factors)

    factors = [(FactorMark.POSITIVE, jeita_label), _active_bits_factor(evidence, fully_used=True)]
    if sr > 48000:
        factors.append((FactorMark.POSITIVE, "Source manipulation: None detected"))
        factors.append((
            FactorMark.POSITIVE,
            f"Content above 26 kHz present ({ultrasonic.rel_peak_db:.1f} dB relative to peak)",
        ))
        factors.append(_confidence_factor(Confidence.HIGH))
        return Decision(Verdict.HIRES, Confidence.HIGH, BadgeColor.HIRES, factors)

    if cliff.is_located:
        factors.append((
            FactorMark.INFO,
            f"Source manipulation: None detected (cutoff at {cliff.freq/1000:.2f} kHz, above lossy threshold)",
        ))
        factors.append((FactorMark.POSITIVE, "No lossy cutoff or quantization-hole indications detected"))
    else:
        factors.append((
            FactorMark.POSITIVE,
            f"Source manipulation: None detected (bandwidth up to {audio.nyquist/1000:.2f} kHz)",
        ))
        factors.append((FactorMark.POSITIVE, "No cutoff or quantization-hole indications detected"))
    factors.append((FactorMark.INFO, "Confidence: Medium-High (sample rate ≤ 48 kHz)"))
    return Decision(Verdict.HIRES, Confidence.MEDIUM_HIGH, BadgeColor.HIRES, factors)


def _decide_other_pcm(evidence: FileEvidence) -> Decision:
    audio = evidence.audio
    factors: list[Factor] = [
        (FactorMark.POSITIVE, f"Format {audio.format_name} ({audio.subtype})"),
        _confidence_factor(Confidence.LOW),
    ]
    return Decision(Verdict.LOSSLESS, Confidence.LOW, BadgeColor.HIRES_QUALIFIED, factors)