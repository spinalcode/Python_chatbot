#!/usr/bin/env python3
"""
Verify what configuration is actually being used
"""

import json
import sys

print("="*70)
print("CONFIGURATION VERIFICATION")
print("="*70)

# Check config file
try:
    from config_enhanced import (
        SYSTEM_PROMPT, 
        KEEP_RECENT_MESSAGES, 
        MAX_HISTORY_TOKENS,
        OLLAMA_MODEL
    )
    
    print(f"\nConfig loaded successfully")
    print(f"\nOLLAMA_MODEL: {OLLAMA_MODEL}")
    print(f"KEEP_RECENT_MESSAGES: {KEEP_RECENT_MESSAGES}")
    print(f"MAX_HISTORY_TOKENS: {MAX_HISTORY_TOKENS:,}")
    
    prompt_len = len(SYSTEM_PROMPT)
    prompt_tokens = prompt_len // 4
    
    print(f"\nSystem Prompt:")
    print(f"  Length: {prompt_len:,} chars")
    print(f"  Tokens: ~{prompt_tokens:,}")
    print(f"  First 150 chars: {SYSTEM_PROMPT[:150]}")
    
    if prompt_tokens > 500:
        print(f"\n❌ PROBLEM: Prompt is still {prompt_tokens} tokens!")
        print("   Expected: ~150 tokens")
    else:
        print(f"\n✓ Prompt size is good")
        
except Exception as e:
    print(f"\n❌ Error loading config: {e}")
    sys.exit(1)

# Check main.py options
print("\n" + "="*70)
print("CHECKING main.py OPTIONS")
print("="*70)

try:
    with open("main.py", "r", encoding="utf-8") as f:
        content = f.read()
    
    # Look for num_predict
    if '"num_predict": -1' in content:
        print("\n❌ FOUND: num_predict: -1")
        print("   This causes 6-7s delay!")
        print("   Need to remove or change to 256")
    elif '"num_predict": 256' in content:
        print("\n✓ GOOD: num_predict: 256")
    elif 'num_predict' not in content:
        print("\n✓ GOOD: num_predict not set (using default)")
    else:
        print("\n? num_predict is set to something else")
        # Find it
        import re
        match = re.search(r'"num_predict":\s*(\d+|-?\d+)', content)
        if match:
            print(f"   Value: {match.group(1)}")
    
    # Look for num_ctx
    if '"num_ctx": 4096' in content:
        print("✓ num_ctx: 4096")
    elif '"num_ctx": 2048' in content:
        print("✓ num_ctx: 2048")
    else:
        import re
        match = re.search(r'"num_ctx":\s*(\d+)', content)
        if match:
            print(f"  num_ctx: {match.group(1)}")
            
except Exception as e:
    print(f"\n❌ Error reading main.py: {e}")

# Make a test request to see actual parameters
print("\n" + "="*70)
print("TEST REQUEST SIMULATION")
print("="*70)

try:
    from conversation_memory_optimized import build_messages_for_chat_api, load_conversation_history
    
    load_conversation_history()
    messages = build_messages_for_chat_api()
    
    total_chars = sum(len(msg['content']) for msg in messages)
    total_tokens = total_chars // 4
    
    print(f"\nMessages that will be sent: {len(messages)}")
    print(f"Total characters: {total_chars:,}")
    print(f"Total tokens: ~{total_tokens:,}")
    
    if total_tokens < 300:
        print("\n✓ Context is small - should be fast!")
        print("  Expected latency: 2-3s (if num_predict is fixed)")
    else:
        print(f"\n⚠️ Context is {total_tokens} tokens")
        print("  This might add delay")
        
except Exception as e:
    print(f"\n❌ Error: {e}")

print("\n" + "="*70)
print("RECOMMENDATION")
print("="*70)

print("""
Based on your latest run showing 9.8s and 11.8s latency:

1. Check that main.py actually has num_predict removed or set to 256
2. Verify you edited the RIGHT main.py file
3. Make sure Python isn't using cached .pyc files

Try this:
1. Close Python
2. Delete __pycache__ folder
3. Edit main.py and verify num_predict line
4. Run again

The increasing latency (9.8s → 11.8s) suggests something is
accumulating or loading state each request.
""")