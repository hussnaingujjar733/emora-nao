import re
from enum import StrEnum

from pydantic import BaseModel


class Emotion(StrEnum):
    NEUTRAL = "neutral"
    JOY = "joy"
    SADNESS = "sadness"
    CONCERN = "concern"
    SURPRISE = "surprise"
    EXCITEMENT = "excitement"


class Interpretation(BaseModel):
    emotion: Emotion
    uncertain: bool = False
    correction: bool = False
    clarification: str | None = None


CUES = {
    Emotion.JOY: r"passed|happy|relieved|glad|great|delighted",
    Emotion.SADNESS: r"failed|sad|disappointed|upset|unhappy",
    Emotion.CONCERN: r"worried|anxious|scared|nervous",
    Emotion.SURPRISE: r"surprised|unexpected|shocked",
    Emotion.EXCITEMENT: r"excited|thrilled|can't wait",
}


def interpret(text: str, previous: Emotion | None) -> Interpretation:
    normalized = text.lower().replace("’", "'")
    correction = previous is not None and bool(
        re.match(r"\s*(actually\b|i meant\b|that's not what i meant\b|no[, ]|to clarify\b)", normalized)
    )
    candidates = [emotion for emotion, pattern in CUES.items()
                  if re.search(rf"\b(?:{pattern})\b", normalized)]
    negated = candidates and re.search(r"\b(?:not|never|hardly)\b|n't\b", normalized)
    if len(candidates) > 1 or negated:
        return Interpretation(emotion=Emotion.NEUTRAL, uncertain=True,
                              clarification="How are you feeling about what happened?")
    if not candidates and re.search(r"\b(?:i guess|maybe|i don't know|it's complicated)\b", normalized):
        return Interpretation(emotion=Emotion.NEUTRAL, uncertain=True,
                              clarification="Would you like to tell me a bit more about how you feel?")
    return Interpretation(emotion=candidates[0] if candidates else Emotion.NEUTRAL,
                          correction=correction and bool(candidates))


def expression_for(interpretation: Interpretation) -> Emotion:
    if interpretation.emotion == Emotion.SADNESS:
        return Emotion.CONCERN
    return interpretation.emotion
