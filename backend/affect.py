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
    ANGER = "anger"
    FRUSTRATION = "frustration"
    FEAR = "fear"
    RELIEF = "relief"


class Expression(StrEnum):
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
    Emotion.JOY: r"happy|glad|great|delighted",
    Emotion.SADNESS: r"sad|disappointed|upset|unhappy",
    Emotion.CONCERN: r"worried|anxious|nervous|concerned",
    Emotion.SURPRISE: r"surprised|unexpected|shocked",
    Emotion.EXCITEMENT: r"excited|thrilled|can't wait",
    Emotion.ANGER: r"angry|furious|enraged",
    Emotion.FRUSTRATION: r"frustrated|frustrating|fed up",
    Emotion.FEAR: r"afraid|scared|frightened|terrified",
    Emotion.RELIEF: r"relieved|what a relief|a weight off my (?:mind|shoulders)",
}

OUTCOMES = {Emotion.JOY: r"passed", Emotion.SADNESS: r"failed"}


def states_emotion(text: str, emotion: Emotion) -> bool:
    cue = CUES.get(emotion)
    return cue is not None and bool(re.search(
        rf"\bi(?:'m| am| feel)\s+(?:(?:really|very|so|quite|a bit)\s+)?(?:{cue})\b",
        text.lower().replace("’", "'"),
    ))


def interpret(text: str, previous: Emotion | None) -> Interpretation:
    normalized = text.lower().replace("’", "'")
    correction = previous is not None and bool(
        re.match(r"\s*(actually\b|i meant\b|that's not what i meant\b|no[, ]|to clarify\b)", normalized)
    )
    candidates = {emotion for emotion, pattern in CUES.items()
                  if re.search(rf"\b(?:{pattern})\b", normalized)}
    if not any(states_emotion(normalized, emotion) for emotion in candidates):
        candidates.update(emotion for emotion, pattern in OUTCOMES.items()
                          if re.search(rf"\b{pattern}\b", normalized))
    negated = candidates and re.search(r"\b(?:not|never|hardly)\b|n't\b", normalized.replace("can't wait", ""))
    if len(candidates) > 1 or negated:
        return Interpretation(emotion=Emotion.NEUTRAL, uncertain=True,
                              clarification="How are you feeling about what happened?")
    if not candidates and re.search(r"\b(?:i guess|maybe|i don't know|it's complicated)\b", normalized):
        return Interpretation(emotion=Emotion.NEUTRAL, uncertain=True,
                              clarification="Would you like to tell me a bit more about how you feel?")
    return Interpretation(emotion=next(iter(candidates), Emotion.NEUTRAL),
                          correction=correction and bool(candidates))


def expression_for(interpretation: Interpretation) -> Expression:
    emotion = interpretation.emotion
    if emotion in {Emotion.SADNESS, Emotion.ANGER, Emotion.FRUSTRATION, Emotion.FEAR}:
        return Expression.CONCERN
    if emotion == Emotion.RELIEF:
        return Expression.JOY
    return Expression(emotion.value)
