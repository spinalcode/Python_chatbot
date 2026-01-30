#!/usr/bin/env python3
"""
FRESH START TEST
Ensures config is applied and history is cleared.
"""

import os
import shutil

print("="*70)
print("APPLYING AGGRESSIVE OPTIMIZATION")
print("="*70)

# Step 1: Backup current config
if os.path.exists("config_enhanced.py"):
    if not os.path.exists("config_enhanced.backup"):
        shutil.copy("config_enhanced.py", "config_enhanced.backup")
        print("✓ Backed up config_enhanced.py")
    else:
        print("✓ Backup already exists")

# Step 2: Replace with aggressive config
if os.path.exists("config_aggressive.py"):
    shutil.copy("config_aggressive.py", "config_enhanced.py")
    print("✓ Replaced config with aggressive version")
else:
    print("❌ config_aggressive.py not found!")
    print("   Make sure you have the file in the same directory")
    exit(1)

# Step 3: Delete conversation history
if os.path.exists("conversation_history.json"):
    os.remove("conversation_history.json")
    print("✓ Deleted old conversation history")
else:
    print("✓ No history file to delete")

# Step 4: Show what will be used
print("\n" + "="*70)
print("CONFIGURATION CHECK")
print("="*70)

from config_enhanced import SYSTEM_PROMPT, KEEP_RECENT_MESSAGES, MAX_HISTORY_TOKENS

prompt_chars = len(SYSTEM_PROMPT)
prompt_tokens = prompt_chars // 4

print(f"\nSystem Prompt:")
print(f"  Characters: {prompt_chars:,}")
print(f"  Tokens:     ~{prompt_tokens:,}")

print(f"\nMemory Settings:")
print(f"  KEEP_RECENT_MESSAGES: {KEEP_RECENT_MESSAGES}")
print(f"  MAX_HISTORY_TOKENS:   {MAX_HISTORY_TOKENS:,}")

print(f"\nExpected Context (first request):")
print(f"  System Prompt: ~{prompt_tokens} tokens")
print(f"  History:       0 tokens (fresh start)")
print(f"  User Input:    ~10-50 tokens")
print(f"  ────────────────────────────")
print(f"  TOTAL:         ~{prompt_tokens + 30} tokens")

if prompt_tokens < 150:
    print(f"\n✓ OPTIMIZED! Should see 3-4s LLM latency")
elif prompt_tokens < 500:
    print(f"\n⚠️  Moderate size. Should see 4-6s LLM latency")
else:
    print(f"\n❌ Still too large! Expected <150 tokens, got {prompt_tokens}")

print("\n" + "="*70)
print("NEXT STEP")
print("="*70)
print("\nRun: python main_timing_debug.py")
print("\nYou should see:")
print("  LLM Latency:  3-4s (instead of 9-10s)")
print("  First token:  3-4s")
print("  Context:      ~100-200 tokens (instead of 2,500)")
