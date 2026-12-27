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
    clarification_reason: str | None = None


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

# Match a speaker's own statement, including a correction at the start of a sentence.
STATEMENT_START = r"(?:^|(?<=[.!?;]))\s*(?:(?:actually|to clarify|i meant|no)\b[, ]+\s*)?(?=[^.!?;]*(?:[.!;]|$))"
INDIRECT_CUES = {
    Emotion.SURPRISE: re.compile(STATEMENT_START + r"(?:(?:this|that|it) "
                               r"(?:came out of (?:nowhere|the blue)|caught me off guard|took me by surprise)"
                               r"|i (?:(?:(?:didn't|did not) see|never saw) (?:this|that|it) coming"
                               r"|(?:(?:didn't|did not) expect|never expected) (?:this|that|it)"
                               r"|was (?:caught off guard|taken aback))"
                               r"|(?:this|that|it|the [a-z]+(?: [a-z]+){0,3}) was the last thing i expected)\b"),
    Emotion.EXCITEMENT: re.compile(STATEMENT_START + r"(?:i can hardly wait"
                                 r"|i(?: am|'m) (?:eager to|looking forward to|counting (?:down )?the days (?:to|until))"
                                 r"|i've been looking forward to)\b"),
}
HEDGES = re.compile(r"\b(?:i guess|maybe|i don't know|it's complicated)\b")
AMBIGUOUS_SELF_REPORT = re.compile(
    STATEMENT_START + r"i(?:'m| am| feel) (?:feeling )?(?:(?:a bit|very|really|quite) )?(?:tense|on edge)\b"
)
THIRD_PERSON_REPORT = re.compile(r"(?:he|she|they|my [a-z]+) (?:said|wrote|explained|told me) "
                                 r"(?:that )?(?:he|she|they) (?P<statement>[^.!?;]+)[.!]?")



def states_emotion(text: str, emotion: Emotion) -> bool:
    cue = CUES.get(emotion)
    return cue is not None and bool(re.search(
        rf"\bi(?:'m| am| feel)\s+(?:(?:really|very|so|quite|a bit)\s+)?(?:{cue})\b",
        text.lower().replace("’", "'"),
    ))


def indirect_matches(text: str) -> list[tuple[Emotion, str]]:
    # Preserve offsets while ignoring quotations, including quoted multi-sentence speech.
    unquoted = re.sub(r'["“][^"”]*["”]', lambda match: " " * len(match.group()), text)
    return [(emotion, text[match.start():match.end()])
            for emotion, pattern in INDIRECT_CUES.items() for match in pattern.finditer(unquoted)]


def supports_emotion(text: str, emotion: Emotion) -> bool:
    return states_emotion(text, emotion) or (
        emotion in INDIRECT_CUES and
        any(candidate == emotion for candidate, _ in indirect_matches(text.lower().replace("’", "'")))
    )


def reports_third_person(text: str) -> bool:
    report = THIRD_PERSON_REPORT.fullmatch(text.lower().replace("’", "'"))
    return bool(report and not re.search(r"\b(?:i|me|my)\b", report["statement"]))


def interpret(text: str, previous: Emotion | None) -> Interpretation:
    normalized = text.lower().replace("’", "'")
    correction = previous is not None and bool(
        re.match(r"\s*(actually\b|i meant\b|that's not what i meant\b|no[, ]|to clarify\b)", normalized)
    )
    candidates = {emotion for emotion, pattern in CUES.items()
                  if re.search(rf"\b(?:{pattern})\b", normalized)}
    idioms = indirect_matches(normalized)
    candidates.update(emotion for emotion, _ in idioms)
    if not any(states_emotion(normalized, emotion) for emotion in candidates):
        candidates.update(emotion for emotion, pattern in OUTCOMES.items()
                          if re.search(rf"\b{pattern}\b", normalized))
    # Negation inside an idiom concerns the expectation or wait. Other negations still signal ambiguity.
    outside_idioms = normalized.replace("can't wait", "")
    for _, phrase in idioms:
        outside_idioms = outside_idioms.replace(phrase, " ", 1)
    negated = candidates and re.search(r"\b(?:not|never|hardly)\b|n't\b", outside_idioms)
    if len(candidates) > 1 or negated or (idioms and HEDGES.search(normalized)):
        return Interpretation(emotion=Emotion.NEUTRAL, uncertain=True,
                              clarification="How are you feeling about what happened?",
                              clarification_reason="conflicting_cues" if len(candidates) > 1
                              else "negated_cue" if negated else "hedged_indirect_cue")
    if not candidates:
        ambiguous = AMBIGUOUS_SELF_REPORT.search(normalized)
        if ambiguous or HEDGES.search(normalized):
            return Interpretation(emotion=Emotion.NEUTRAL, uncertain=True,
                                  clarification="Would you like to tell me a bit more about how you feel?",
                                  clarification_reason="ambiguous_self_report" if ambiguous else "hedged_text")
    return Interpretation(emotion=next(iter(candidates), Emotion.NEUTRAL),
                          correction=correction and bool(candidates))


def expression_for(interpretation: Interpretation) -> Expression:
    emotion = interpretation.emotion
    if emotion in {Emotion.SADNESS, Emotion.ANGER, Emotion.FRUSTRATION, Emotion.FEAR}:
        return Expression.CONCERN
    if emotion == Emotion.RELIEF:
        return Expression.JOY
    return Expression(emotion.value)
