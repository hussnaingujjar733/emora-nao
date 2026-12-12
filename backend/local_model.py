import logging
from dataclasses import dataclass

import httpx

from .affect import Interpretation
from .openai_provider import ModelResponseError, StructuredReply, Usage, dialogue_prompt
from .research import Condition

logger = logging.getLogger(__name__)


@dataclass
class LocalModelProvider:
    client: httpx.AsyncClient
    model: str
    _verified: bool = False

    provider_id = "local_model"
    timeout = 18.0

    async def generate(self, text: str, interpretation: Interpretation, history: list[dict[str, str]],
                       condition: Condition) -> tuple[StructuredReply, Usage]:
        usage = None
        try:
            if not self._verified:
                models = await self.client.get("models", timeout=3)
                models.raise_for_status()
                if self.model not in {item["id"] for item in models.json()["data"]}:
                    raise ValueError("Configured local model is unavailable")
                self._verified = True

            payload = {
                "model": self.model, "temperature": 0, "max_tokens": 160,
                "chat_template_kwargs": {"enable_thinking": False},
                "messages": [
                    {"role": "system", "content": dialogue_prompt(interpretation, condition)
                     + " Answer in one short sentence and return the structured reply."},
                    *history, {"role": "user", "content": text},
                ],
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": "dialogue_reply", "strict": True, "schema": StructuredReply.model_json_schema(),
                }},
            }
            response = await self.client.post("chat/completions", json=payload, timeout=17)
            response.raise_for_status()
            body = response.json()
            counts = body["usage"]
            usage = Usage(input_tokens=counts["prompt_tokens"], output_tokens=counts["completion_tokens"],
                          estimated_cost_usd=0.0)
            choice, = body["choices"]
            if body["model"] != self.model or choice["finish_reason"] != "stop":
                raise ValueError("Incomplete response or unexpected model identity")
            return StructuredReply.model_validate_json(choice["message"]["content"], strict=True), usage
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            self._verified = False
            logger.warning("Local model response unavailable (%s)", type(error).__name__)
            raise ModelResponseError(usage) from None
