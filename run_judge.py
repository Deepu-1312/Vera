#!/usr/bin/env python3
"""
Run the official judge simulator against your bot.

Requirements:
- Set your LLM API key as an environment variable
- Options: GROQ_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY

Usage:
  set GROQ_API_KEY=gsk_xxx...
  python run_judge.py
"""
import subprocess
import sys
import os

# Configuration
BOT_URL = "https://DeepikaChintamreddy-vera-bot.hf.space"

# Detect available LLM providers
providers = []
if os.environ.get("GROQ_API_KEY"):
    providers.append(("groq", os.environ["GROQ_API_KEY"], "groq"))
if os.environ.get("OPENAI_API_KEY"):
    providers.append(("openai", os.environ["OPENAI_API_KEY"], "gpt-4o"))
if os.environ.get("GEMINI_API_KEY"):
    providers.append(("gemini", os.environ["GEMINI_API_KEY"], "gemini-2.0-flash"))
if os.environ.get("ANTHROPIC_API_KEY"):
    providers.append(("anthropic", os.environ["ANTHROPIC_API_KEY"], "claude-3-5-sonnet-20241022"))

if not providers:
    print("ERROR: No LLM API keys found!")
    print("\nSet one of these environment variables:")
    print("  set GROQ_API_KEY=your_key")
    print("  set OPENAI_API_KEY=your_key")
    print("  set GEMINI_API_KEY=your_key")
    print("  set ANTHROPIC_API_KEY=your_key")
    sys.exit(1)

# Use first available provider
provider_name, api_key, model = providers[0]

print("=" * 70)
print("VERA-BOT: Official Judge Simulator")
print("=" * 70)
print(f"\nBot URL: {BOT_URL}")
print(f"LLM Provider: {provider_name}")
print(f"Model: {model}")
print("\nRunning judge simulator...")
print("=" * 70)
print()

# Prepare judge_simulator.py configuration
judge_code = f"""
import sys
sys.path.insert(0, '.')

# Configuration
BOT_URL = "{BOT_URL}"
LLM_PROVIDER = "{provider_name}"
LLM_API_KEY = "{api_key}"
LLM_MODEL = "{model}"
TEST_SCENARIO = "all"

# Load and run judge_simulator
exec(open('judge_simulator.py').read(), globals())
"""

# Run the judge simulator
try:
    result = subprocess.run(
        [sys.executable, "-c", judge_code],
        cwd=".",
        capture_output=False,
        text=True
    )
    sys.exit(result.returncode)
except Exception as e:
    print(f"ERROR: Failed to run judge simulator: {e}")
    sys.exit(1)
