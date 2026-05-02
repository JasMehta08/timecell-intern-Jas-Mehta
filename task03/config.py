"""
Configuration for the AI Portfolio Explainer.

All provider settings, model IDs, and per-token cost rates live here.
To switch providers or models, change values here or set env vars in .env.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Provider selection
# ---------------------------------------------------------------------------

# "bedrock" (default) or "groq"
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "bedrock")

# ---------------------------------------------------------------------------
# AWS Bedrock
# ---------------------------------------------------------------------------

AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")

# Claude 3.5 Sonnet v2 — best reasoning quality for financial advice.
# To use a cheaper/faster model, swap to:
#   "anthropic.claude-3-5-haiku-20241022-v1:0"  (faster, ~10x cheaper)
#   "anthropic.claude-3-haiku-20240307-v1:0"    (legacy, cheapest)
#
# If you get a ResourceNotFoundException, your account may need cross-region
# inference. Try the "us." prefixed profile IDs:
#   "us.anthropic.claude-3-5-sonnet-20241022-v2:0"
BEDROCK_MODEL_ID: str = os.getenv(
    "BEDROCK_MODEL_ID",
    "anthropic.claude-3-5-sonnet-20241022-v2:0",
)

# ---------------------------------------------------------------------------
# Groq (free-tier fallback — https://console.groq.com)
# ---------------------------------------------------------------------------

GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL_ID: str = os.getenv("GROQ_MODEL_ID", "llama-3.3-70b-versatile")
GROQ_API_URL: str = "https://api.groq.com/openai/v1/chat/completions"

# ---------------------------------------------------------------------------
# LLM call parameters
# ---------------------------------------------------------------------------

# Low temperature → consistent, factual output. Increase to 0.5-0.7 for more
# varied language if you run the same portfolio multiple times.
TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.3"))
MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "1024"))

# ---------------------------------------------------------------------------
# Cost rates (USD per 1 million tokens) — used for usage reporting only.
# Rates are approximate and may change; verify at aws.amazon.com/bedrock/pricing
# ---------------------------------------------------------------------------

COST_RATES: dict[str, dict[str, float]] = {
    # Claude 3.5 Sonnet v2 on Bedrock (on-demand pricing)
    "bedrock": {
        "input_per_1m": 3.00,
        "output_per_1m": 15.00,
    },
    # Groq free tier — no charge
    "groq": {
        "input_per_1m": 0.0,
        "output_per_1m": 0.0,
    },
}
