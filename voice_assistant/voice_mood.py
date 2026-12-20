"""Lightweight, local vocal-delivery cues for response tone adaptation."""

from array import array


def infer_voice_delivery(pcm_data: bytes, sample_rate: int, transcript: str) -> str:
    """Estimate vocal delivery from normalized audio energy and speaking rate."""
    if sample_rate <= 0 or len(pcm_data) < 2 or not transcript.strip():
        return "neutral"

    sample_count = len(pcm_data) // 2
    duration = sample_count / sample_rate
    if duration < 0.4:
        return "neutral"

    samples = array("h")
    samples.frombytes(pcm_data[:sample_count * 2])
    if not samples:
        return "neutral"

    rms = (sum(sample * sample for sample in samples) / len(samples)) ** 0.5
    normalized_rms = rms / 32768
    if normalized_rms < 0.003:
        return "neutral"

    words_per_second = len(transcript.split()) / duration

    if normalized_rms >= 0.12 and words_per_second >= 2.7:
        return "high_energy"
    if normalized_rms <= 0.035 and words_per_second <= 1.7:
        return "soft"
    return "neutral"
