from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel

DEFAULT_MODEL = "gpt-4.1"

T = TypeVar("T", bound=BaseModel)


def get_client() -> OpenAI:
    return OpenAI()


def parse_chat(
    messages: list[dict], response_format: type[T], model: str = DEFAULT_MODEL
) -> T:
    completion = get_client().chat.completions.parse(
        model=model,
        messages=messages,
        response_format=response_format,
    )
    parsed = completion.choices[0].message.parsed
    if parsed is None:
        raise ValueError("OpenAI returned no parsed response")
    return parsed
