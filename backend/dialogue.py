import re
from typing import Protocol

from .affect import Emotion, Interpretation


class DialogueProvider(Protocol):
    async def reply(self, text: str, interpretation: Interpretation) -> str: ...


def repeats_user_statement(reply: str, text: str) -> bool:
    statement = text.casefold().replace("’", "'").rstrip(".!? ")
    return bool(re.match(r"i\b", statement) and re.match(
        rf"{re.escape(statement)}(?:[.!?]|$)", reply.casefold().replace("’", "'"),
    ))


class DemoProvider:
    async def reply(self, text: str, interpretation: Interpretation) -> str:
        if interpretation.clarification:
            return interpretation.clarification
        if interpretation.correction:
            if "relieved" in text.lower():
                return "Thanks for clarifying. I'm glad you feel relieved."
            return f"Thanks for clarifying. I understand you're feeling {interpretation.emotion.value}."
        return {
            Emotion.JOY: "That's wonderful news! What are you most proud of?",
            Emotion.SADNESS: "That sounds disappointing. Would you like to talk about what happened?",
            Emotion.CONCERN: "That sounds stressful. What part is weighing on you most?",
            Emotion.SURPRISE: "That sounds unexpected. How did you react?",
            Emotion.EXCITEMENT: "That sounds exciting! What are you looking forward to?",
            Emotion.ANGER: "I hear that you're angry. What would help right now?",
            Emotion.FRUSTRATION: "That sounds frustrating. Which part has been the hardest?",
            Emotion.FEAR: "That sounds frightening. What would help you feel more at ease?",
            Emotion.RELIEF: "That sounds like a relief. What helped things change?",
            Emotion.NEUTRAL: "I'm listening. What would you like to talk about?",
        }[interpretation.emotion]
