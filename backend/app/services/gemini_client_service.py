"""Shared Gemini API client configuration."""

import os

from google import genai
from google.genai import types


class GeminiConfigurationError(Exception):
    """Raised when the shared Gemini API configuration is incomplete."""


def get_gemini_model() -> str:
    model = os.getenv("GEMINI_MODEL", "gemini-helium").strip()
    if not model:
        raise GeminiConfigurationError("Gemini model is not configured on this server.")
    return model


def create_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiConfigurationError("Gemini API is not configured on this server.")
    try:
        timeout_ms = int(os.getenv("GEMINI_REQUEST_TIMEOUT_MS", "300000"))
    except ValueError as error:
        raise GeminiConfigurationError(
            "Gemini request timeout is not configured correctly."
        ) from error
    if timeout_ms <= 0:
        raise GeminiConfigurationError("Gemini request timeout is not configured correctly.")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta", timeout=timeout_ms),
    )
