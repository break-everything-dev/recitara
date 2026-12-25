"""Words for how a line is spoken."""

from recitara.contract.wording.format import join
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation

EMOTIONS = {
    Emotion.NEUTRAL: "plainly",
    Emotion.HAPPY: "happily",
    Emotion.SAD: "sadly",
    Emotion.ANGRY: "angrily",
    Emotion.AFRAID: "afraid",
    Emotion.SURPRISED: "surprised",
    Emotion.DISGUSTED: "disgusted",
    Emotion.TENDER: "tenderly",
    Emotion.AMUSED: "amused",
    Emotion.SOLEMN: "solemnly",
    Emotion.TENSE: "tensely",
    Emotion.PLEADING: "pleading",
    Emotion.SARCASTIC: "sarcastically",
}

LOUDNESS = {
    Loudness.WHISPER: "whispered",
    Loudness.SOFT: "softly",
    Loudness.NORMAL: "normal voice",
    Loudness.LOUD: "loudly",
    Loudness.SHOUT: "shouted",
}

VOCALISATIONS = {
    Vocalisation.PANTING: "out of breath",
    Vocalisation.LAUGHING: "laughing",
    Vocalisation.SOBBING: "sobbing",
    Vocalisation.SIGHING: "sighing",
    Vocalisation.TREMBLING: "trembling",
    Vocalisation.YAWNING: "yawning",
    Vocalisation.COUGHING: "coughing",
    Vocalisation.HOARSE: "hoarse",
    Vocalisation.MUFFLED: "muffled",
}


def describe_delivery(delivery: Delivery) -> str:
    """Return "whispered, afraid", or nothing for a line without direction."""
    words = []
    if delivery.loudness is not Loudness.NORMAL:
        words.append(LOUDNESS[delivery.loudness])
    if delivery.emotion is not Emotion.NEUTRAL:
        words.append(EMOTIONS[delivery.emotion])
    words += [VOCALISATIONS[v] for v in delivery.vocalisations]
    if delivery.pace <= 0.9:
        words.append("slowly")
    elif delivery.pace >= 1.1:
        words.append("quickly")
    return join(words)


def pace_words(pace: float) -> str:
    """Say how quick a line is, compared to how this voice usually speaks."""
    return "slower" if pace < 0.95 else "quicker" if pace > 1.05 else "as usual"


def strength_words(intensity: float) -> str:
    """Say how strong a mood is."""
    return "a hint" if intensity < 0.35 else "strong" if intensity > 0.7 else "clear"
