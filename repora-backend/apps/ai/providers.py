"""
Repora AI Provider Abstraction
Supports OpenRouter, Google Gemini, and a deterministic repository-grounded fallback.
"""
import requests
from django.conf import settings
from core.exceptions import AIProviderException

def post_completion(provider, endpoint, headers, payload):
    for attempt in range(2):
        try:
            response = requests.post(endpoint, json=payload, headers=headers, timeout=12)
            if response.ok:
                return response.json()
            code = response.status_code
            if code in (500, 502, 503, 504) and attempt == 0 and not response.headers.get("Retry-After"):
                continue
            if code in (401, 403):
                raise AIProviderException(f"{provider} rejected authentication or access.")
            if code == 429:
                raise AIProviderException(f"{provider} rate limited this request.")
            raise AIProviderException(f"{provider} returned HTTP {code}.")
        except requests.Timeout:
            if attempt:
                raise AIProviderException(f"{provider} timed out.") from None
        except requests.RequestException:
            raise AIProviderException(f"{provider} connection failed.") from None


class AIProvider:
    """Abstract base class for Repora AI providers."""
    name = "base"

    def generate_answer(self, system_prompt: str, user_prompt: str, context: dict) -> str:
        raise NotImplementedError("AIProvider subclasses must implement generate_answer.")


class OpenRouterProvider(AIProvider):
    name = "openrouter"

    def __init__(self, api_key: str = None, model: str = None):
        self.api_key = api_key or getattr(settings, 'OPENROUTER_API_KEY', '')
        self.model = model or getattr(settings, 'OPENROUTER_MODEL', 'anthropic/claude-3.5-sonnet')
        self.endpoint = "https://openrouter.ai/api/v1/chat/completions"

    def generate_answer(self, system_prompt: str, user_prompt: str, context: dict) -> str:
        if not self.api_key:
            raise AIProviderException("OpenRouter API key is not configured.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://repora.dev",
            "X-Title": "Repora"
        }

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2
        }

        try:
            data = post_completion("OpenRouter", self.endpoint, headers, payload)
            return data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise AIProviderException("OpenRouter returned invalid output.") from None


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str = None, model: str = None):
        self.api_key = api_key or getattr(settings, 'GEMINI_API_KEY', '')
        self.model = model or getattr(settings, 'GEMINI_MODEL', 'gemini-1.5-pro')

    def generate_answer(self, system_prompt: str, user_prompt: str, context: dict) -> str:
        if not self.api_key:
            raise AIProviderException("Gemini API key is not configured.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        headers = {"Content-Type": "application/json", "x-goog-api-key": self.api_key}

        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{
                "parts": [{"text": user_prompt}]
            }],
            "generationConfig": {
                "temperature": 0.2
            }
        }

        try:
            data = post_completion("Gemini", url, headers, payload)
            candidates = data.get("candidates", [])
            if not candidates:
                raise AIProviderException("Gemini returned empty response.")
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                raise AIProviderException("Gemini response missing content.")
            return parts[0].get("text", "")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise AIProviderException("Gemini returned invalid output.") from None


class DeterministicFallbackProvider(AIProvider):
    """
    Intelligent evidence-grounded codebase answerer that analyzes repository context,
    symbols, architecture, and Start Here to provide structured answers when external API keys are omitted.
    """
    name = "deterministic_fallback"

    def generate_answer(self, system_prompt: str, user_prompt: str, context: dict) -> str:
        matches = context.get("matches", [])
        files = list(dict.fromkeys(context.get("evidence_files", [])))[:5]
        if not files:
            return "The indexed repository evidence is insufficient to answer this question."
        lines = ["These indexed matches are starting points for inspection."]
        for match in matches[:5]:
            lines.append(f"- {match['file']} ({match['reason']})")
        lines.extend(["", "Evidence:", *(f"- {file}" for file in files)])
        return "\n".join(lines)
