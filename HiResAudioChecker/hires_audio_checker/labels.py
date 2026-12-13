class Verdict:
    LOSSY = "Lossy"
    LOSSLESS_SUB_CD = "Lossless (Sub-CD)"
    UPSAMPLING = "Upsampling"
    CD_QUALITY = "CD Quality"
    CD_QUALITY_UPSCALED = "CD Quality (Upscaled)"
    HIRES = "Hi-Res (JEITA Spec)"
    HIRES_BAND_LIMITED = "Hi-Res (Band-Limited)"
    HIRES_16BIT_UPSCALED = "Hi-Res (16-bit Upscaled)"
    LOSSLESS = "Lossless"
    NON_PCM_DSD = "Non-PCM (DSD)"
    ERROR = "Error"


class Confidence:
    HIGH = "High"
    MEDIUM_HIGH = "Medium-High"
    MEDIUM = "Medium"
    LOW_MEDIUM = "Low-Medium"
    LOW = "Low"


class JeitaCategory:
    LOSSY = "LOSSY"
    NON_PCM = "NON_PCM"
    SUB_CD = "SUB_CD"
    CD_SPEC = "CD_SPEC"
    HIRES_SPEC = "HIRES_SPEC"
    UNKNOWN = "UNKNOWN"


class FactorMark:
    POSITIVE = "[+]"
    NEGATIVE = "[-]"
    WARNING = "[!]"
    INFO = "[i]"


class BadgeColor:
    FAIL = "#dc2626"
    NEUTRAL = "#6b7280"
    SUSPECT = "#d97706"
    CD = "#2563eb"
    HIRES_QUALIFIED = "#0d9488"
    HIRES = "#16a34a"


class InfoLabel:
    FORMAT = "Format"
    SAMPLE_RATE = "Sample Rate"
    BIT_DEPTH = "Bit Depth"
    DURATION = "Duration / Channels"
    JEITA = "JEITA Standard"
    CUTOFF = "Spectrum Cutoff"
    DEEPEST_DROP = "Deepest Drop (>10 kHz)"
    MDCT = "MDCT Holes / Consensus"
    INTERPOLATION = "Interpolation Artifacts"
    ULTRASONIC = "Energy >26 kHz"

    ORDER = [
        FORMAT, SAMPLE_RATE, BIT_DEPTH, DURATION, JEITA,
        CUTOFF, DEEPEST_DROP, MDCT, INTERPOLATION, ULTRASONIC,
    ]