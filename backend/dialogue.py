from typing import Protocol

from .affect import Emotion, Interpretation


class DialogueProvider(Protocol):
    async def reply(self, text: str, interpretation: Interpretation) -> str: ...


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
            Emotion.NEUTRAL: "I'm listening. What would you like to talk about?",
        }[interpretation.emotion]
