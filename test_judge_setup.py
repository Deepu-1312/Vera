#!/usr/bin/env python3
"""
Simple test to verify judge simulator connectivity and API key.
"""
import json
import os
import requests

print("=" * 70)
print("JUDGE SIMULATOR DIAGNOSTIC TEST")
print("=" * 70)
print()

# Test 1: Check bot connectivity
print("TEST 1: Bot Connectivity")
BOT_URL = "https://DeepikaChintamreddy-vera-bot.hf.space"
try:
    resp = requests.get(f"{BOT_URL}/v1/healthz", timeout=10)
    print(f"  Status: {resp.status_code}")
    data = resp.json()
    print(f"  Bot Status: {data.get('status')}")
    print(f"  ✓ Bot is reachable")
except Exception as e:
    print(f"  ✗ Bot connection failed: {e}")
    exit(1)

print()

# Test 2: Check GROQ API connectivity
print("TEST 2: GROQ API Connectivity")
api_key = os.environ.get("GROQ_API_KEY", "")
if not api_key:
    print("  GROQ_API_KEY not set in environment. Skipping.")
else:

try:
    # Try a simple GROQ API call
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "llama-3.1-70b-versatile",
        "messages": [
            {"role": "user", "content": "Say hello"}
        ],
        "max_tokens": 10
    }
    
    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=10
    )
    
    print(f"  Status Code: {resp.status_code}")
    
    if resp.status_code == 200:
        print(f"  ✓ GROQ API key is valid")
        result = resp.json()
        print(f"  Response: {result['choices'][0]['message']['content']}")
    elif resp.status_code == 401:
        print(f"  ✗ API key is invalid (401 Unauthorized)")
    elif resp.status_code == 403:
        print(f"  ✗ API key access denied (403 Forbidden)")
        print(f"     Check if key has permission for llama-3.1-70b model")
    else:
        print(f"  ✗ API returned status {resp.status_code}")
        print(f"  Response: {resp.text}")
        
except Exception as e:
    print(f"  ✗ GROQ connection failed: {e}")

print()
print("=" * 70)
