"""Generate text through the OpenAI Responses API."""

from openai import APIConnectionError, APIError, AuthenticationError, OpenAI, RateLimitError

from app.core.config import OpenAIConfigurationError, OpenAISettings


class OpenAIRequestError(RuntimeError):
    """The OpenAI request failed or did not return usable text."""


def generate_text(prompt: str, *, instructions: str | None = None) -> str:
    """Return completed response text for a single prompt."""
    settings = OpenAISettings.from_environment()
    try:
        with OpenAI(
            api_key=settings.api_key,
            base_url="https://api.openai.com/v1",
            timeout=20.0,
            max_retries=1,
        ) as client:
            response = client.responses.create(
                model=settings.model,
                input=prompt,
                instructions=instructions,
                max_output_tokens=1024,
                store=False,
            )
    except AuthenticationError:
        raise OpenAIRequestError("OpenAI rejected the credentials. Check OPENAI_API_KEY.") from None
    except RateLimitError:
        raise OpenAIRequestError("OpenAI could not serve the request. Check your API quota and rate limits.") from None
    except APIConnectionError:
        raise OpenAIRequestError("Could not reach OpenAI. Check your network connection and try again.") from None
    except APIError:
        raise OpenAIRequestError("OpenAI rejected the request. Check your model and project access.") from None

    if response.status != "completed":
        raise OpenAIRequestError("OpenAI did not complete the response.")
    text = response.output_text.strip()
    if not text:
        raise OpenAIRequestError("OpenAI returned no text.")
    return text


if __name__ == "__main__":
    try:
        print(generate_text("Reply with only the words QueryPilot is connected."))
    except (OpenAIConfigurationError, OpenAIRequestError) as error:
        raise SystemExit(str(error)) from None
