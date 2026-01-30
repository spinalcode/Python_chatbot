#!/usr/bin/env python3
"""
Show EXACTLY what's being sent to Ollama
"""

from config_enhanced import SYSTEM_PROMPT, KEEP_RECENT_MESSAGES
from conversation_memory_optimized import build_messages_for_chat_api, load_conversation_history

print("="*70)
print("ACTUAL CONTEXT ANALYSIS")
print("="*70)

# Load any existing history
load_conversation_history()

# Simulate a simple request
messages = build_messages_for_chat_api()

print(f"\nNumber of messages being sent: {len(messages)}")
print("\nBreakdown:")

total_chars = 0
total_tokens = 0

for i, msg in enumerate(messages, 1):
    role = msg['role']
    content = msg['content']
    chars = len(content)
    tokens = chars // 4
    total_chars += chars
    total_tokens += tokens
    
    preview = content[:60].replace('\n', ' ')
    if len(content) > 60:
        preview += "..."
    
    print(f"\n  Message {i} ({role}):")
    print(f"    Characters: {chars:,}")
    print(f"    Tokens:     ~{tokens:,}")
    print(f"    Preview:    {preview}")

print("\n" + "="*70)
print("TOTALS")
print("="*70)
print(f"  Total Characters: {total_chars:,}")
print(f"  Total Tokens:     ~{total_tokens:,}")

print("\n" + "="*70)
print("DIAGNOSIS")
print("="*70)

if total_tokens < 200:
    print("\n✓ EXCELLENT - Should be 3-4s")
elif total_tokens < 500:
    print("\n✓ GOOD - Should be 4-6s")
elif total_tokens < 1000:
    print("\n⚠️  MODERATE - Expect 6-8s")
elif total_tokens < 2500:
    print("\n⚠️  LARGE - Expect 8-10s")
else:
    print("\n❌ TOO LARGE - Will be slow (9-10s+)")

print(f"\nYour current latency: 9.5s")
print(f"Expected for {total_tokens} tokens: {2 + (total_tokens / 500):.1f}s")

if total_tokens > 1000:
    reduction_needed = total_tokens - 200
    print(f"\nTo reach 3-4s target, need to reduce by ~{reduction_needed} tokens")
    print("This means:")
    if total_tokens > 2000:
        print("  - System prompt is still too large")
    else:
        print("  - Something else is adding tokens")

print("\n" + "="*70)
print("SYSTEM PROMPT CHECK")
print("="*70)

prompt_chars = len(SYSTEM_PROMPT)
prompt_tokens = prompt_chars // 4

print(f"\nCurrent system prompt:")
print(f"  Characters: {prompt_chars:,}")
print(f"  Tokens:     ~{prompt_tokens:,}")
print(f"\nFirst 200 characters:")
print(SYSTEM_PROMPT[:200])
print("...")

if prompt_tokens > 500:
    print(f"\n❌ PROBLEM: System prompt is {prompt_tokens} tokens!")
    print("   The aggressive config should be ~100 tokens")
    print("   You may be using the wrong config file")
elif prompt_tokens > 200:
    print(f"\n⚠️  System prompt is {prompt_tokens} tokens")
    print("   Moderate size, not aggressive")
else:
    print(f"\n✓ System prompt is compact ({prompt_tokens} tokens)")