from dataclasses import dataclass

from ..audio_io import AudioFormat
from ..labels import JeitaCategory


@dataclass(frozen=True)
class JeitaClassification:
    category: str
    label: str


class JEITAClassifier:
    def classify(self, audio: AudioFormat) -> JeitaClassification:
        sr = audio.sample_rate
        bits = audio.reported_bits
        fmt = audio.format_name

        if audio.is_lossy:
            return JeitaClassification(JeitaCategory.LOSSY, f"Lossy codec ({fmt}), not linear PCM")
        if not audio.is_linear_pcm:
            return JeitaClassification(JeitaCategory.NON_PCM, f"Non-PCM ({fmt}), outside JEITA scope")
        if sr < 44100 or bits < 16:
            return JeitaClassification(
                JeitaCategory.SUB_CD, f"Below CD standard ({sr/1000:.1f} kHz / {bits}-bit)"
            )
        if 44100 <= sr <= 48000 and bits == 16:
            return JeitaClassification(JeitaCategory.CD_SPEC, f"CD Spec JEITA ({sr/1000:.1f} kHz / 16-bit)")
        if sr >= 44100 and bits >= 16 and (sr > 48000 or bits > 16):
            conditions = []
            if sr > 48000:
                conditions.append(f"SR {sr/1000:.1f} kHz > 48 kHz")
            if bits > 16:
                conditions.append(f"{bits}-bit > 16-bit")
            return JeitaClassification(
                JeitaCategory.HIRES_SPEC, f"Hi-Res Spec JEITA ({' & '.join(conditions)})"
            )
        return JeitaClassification(JeitaCategory.UNKNOWN, f"PCM ({sr/1000:.1f} kHz / {bits}-bit)")
