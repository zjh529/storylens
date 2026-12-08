from pydantic import BaseModel, ConfigDict, Field


class LLMUsage(BaseModel):
    """Token accounting as returned by an OpenAI-compatible completion."""

    model_config = ConfigDict(frozen=True)

    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    call_count: int = Field(default=0, ge=0)

    def add(self, other: "LLMUsage") -> "LLMUsage":
        return LLMUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
            call_count=self.call_count + other.call_count,
        )


def usage_from_response_body(body: object) -> LLMUsage:
    """Read provider usage without assuming one vendor's field names.

    A completed HTTP response counts as one call even when the body has no
    usage object. Token fields prefer the OpenAI names and fall back to
    ``input_tokens`` / ``output_tokens``.
    """
    if not isinstance(body, dict):
        return LLMUsage()
    raw_usage = body.get("usage")
    if not isinstance(raw_usage, dict):
        return LLMUsage(call_count=1)
    input_tokens = _first_nonnegative_int(raw_usage, ("prompt_tokens", "input_tokens"))
    output_tokens = _first_nonnegative_int(raw_usage, ("completion_tokens", "output_tokens"))
    total_tokens = _first_nonnegative_int(raw_usage, ("total_tokens",))
    if total_tokens == 0 and (input_tokens or output_tokens):
        total_tokens = input_tokens + output_tokens
    return LLMUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        call_count=1,
    )


def _first_nonnegative_int(payload: dict[str, object], keys: tuple[str, ...]) -> int:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            continue
        return max(0, value)
    return 0
