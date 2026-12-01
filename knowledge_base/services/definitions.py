import os
import time

from django.conf import settings
from google import genai
from google.genai import errors, types
from pydantic import BaseModel


class DefinitionReply(BaseModel):
    can_define: bool
    definition: str


UNAVAILABLE = "I can't explain that term reliably from this answer."


def define_term(term: str, answer: str, *, client=None) -> str:
    """Explain a selected word or short phrase in the context of one generated answer."""
    if client is None:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not configured")
        client = genai.Client(api_key=key)

    config = types.GenerateContentConfig(
        system_instruction=(
            "You explain unfamiliar medical terms and complex words to older adults. "
            "Use the supplied answer only to identify the intended meaning of the selected phrase. "
            "Give a short, accurate definition in everyday language, at most two sentences. "
            "Do not diagnose, recommend treatment, add patient-specific advice, or claim the definition "
            "came from a cited document. If the meaning is unclear, set can_define to false."
        ),
        temperature=0.1,
        response_mime_type="application/json",
        response_schema=DefinitionReply,
    )
    contents = f"Selected phrase: {term}\n\nAnswer context: {answer}"
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=settings.GEMINI_CHAT_MODEL, contents=contents, config=config,
            )
            break
        except errors.APIError as exc:
            if exc.code != 429 and exc.code < 500:
                raise RuntimeError("Definition request was rejected") from exc
            if attempt == 2:
                raise RuntimeError("Definition request failed after 3 attempts") from exc
            time.sleep(2 ** attempt)
        except (TimeoutError, ConnectionError) as exc:
            if attempt == 2:
                raise RuntimeError("Definition request failed after 3 attempts") from exc
            time.sleep(2 ** attempt)

    if isinstance(response.parsed, DefinitionReply):
        reply = response.parsed
    else:
        try:
            reply = DefinitionReply.model_validate_json(response.text or "")
        except ValueError as exc:
            raise RuntimeError("Definition response was not in the expected format") from exc
    definition = " ".join(reply.definition.split())
    if not reply.can_define or not definition:
        return UNAVAILABLE
    return definition[:500]
