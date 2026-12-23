"""Words for how a line is spoken."""

from recitara.desktop.model.format import join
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
