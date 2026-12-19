"""Voices used in content (f1, f2, m1, m2) mapped to Piper models.

Only models whose licence allows reuse with attribution are used (see CREDITS.md):
- fr_FR-siwis-medium — SIWIS dataset, CC BY 4.0 (female)
- fr_FR-upmc-medium — UPMC Jessica (0, female) and Pierre (1, male), CC BY-SA 4.0
All are 22,050 Hz so dialogue turns can be joined without resampling.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class VoiceSpec:
    model: str
    speaker: int | None = None
    length_scale: float = 1.0  # > 1 speaks more slowly

    def key(self) -> str:
        return f"{self.model}#{self.speaker}@{self.length_scale}"


VOICE_MAP: dict[str, VoiceSpec] = {
    "f1": VoiceSpec("fr_FR-siwis-medium"),
    "f2": VoiceSpec("fr_FR-upmc-medium", speaker=0),
    "m1": VoiceSpec("fr_FR-upmc-medium", speaker=1),
    "m2": VoiceSpec("fr_FR-upmc-medium", speaker=1, length_scale=1.12),
}
MODELS: list[str] = sorted({spec.model for spec in VOICE_MAP.values()})
