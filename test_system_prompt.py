#!/usr/bin/env python3
"""
Diagnostic script to test if the system prompt is being sent correctly.
Run this to verify Max FPS personality is working.
"""

import requests
import json
from config_enhanced import OLLAMA_MODEL, OLLAMA_CHAT_URL, SYSTEM_PROMPT
from conversation_memory_optimized import build_messages_for_chat_api, add_to_history

def test_system_prompt():
    """Test if system prompt is being included and followed."""
    
    print("="*70)
    print("SYSTEM PROMPT DIAGNOSTIC TEST")
    print("="*70)
    
    # Test 1: Check system prompt content
    print("\n[TEST 1] System Prompt Content")
    print("-"*70)
    print(f"Length: {len(SYSTEM_PROMPT)} characters")
    print(f"Starts with: {SYSTEM_PROMPT[:150]}...")
    
    if "Max FPS" in SYSTEM_PROMPT:
        print("✓ Name 'Max FPS' is in system prompt")
    else:
        print("✗ WARNING: Name 'Max FPS' NOT found in system prompt!")
    
    if "1-2 sentences" in SYSTEM_PROMPT or "1–2 sentences" in SYSTEM_PROMPT:
        print("✓ Brevity instruction is in system prompt")
    else:
        print("✗ WARNING: Brevity instruction NOT found!")
    
    # Test 2: Check if system prompt is included in messages
    print("\n[TEST 2] Message Array Construction")
    print("-"*70)
    
    # Clear history and add a test conversation
    from conversation_memory_optimized import conversation_history
    conversation_history.clear()
    add_to_history("user", "Hello")
    add_to_history("assistant", "Hi there!")
    
    messages = build_messages_for_chat_api()
    
    print(f"Total messages in array: {len(messages)}")
    for i, msg in enumerate(messages):
        role = msg['role']
        content_len = len(msg['content'])
        if role == "system":
            print(f"  [{i}] {role} - {content_len} chars")
            if "Max FPS" in msg['content']:
                print(f"       ✓ Contains 'Max FPS'")
            else:
                print(f"       ✗ Does NOT contain 'Max FPS'")
        else:
            print(f"  [{i}] {role} - {content_len} chars - '{msg['content'][:50]}'")
    
    # Test 3: Make actual API call
    print("\n[TEST 3] Actual API Call")
    print("-"*70)
    
    test_messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "What is your name and what do you do?"}
    ]
    
    payload = {
        "model": OLLAMA_MODEL,
        "messages": test_messages,
        "stream": False,
        "options": {
            "temperature": 0.8,
            "num_predict": 150,  # Limit response length
        }
    }
    
    try:
        print(f"Calling {OLLAMA_CHAT_URL}...")
        response = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            ai_response = result.get("message", {}).get("content", "").strip()
            
            print(f"\nAI Response ({len(ai_response)} chars):")
            print("-"*70)
            print(ai_response)
            print("-"*70)
            
            # Check response
            sentence_count = ai_response.count('.') + ai_response.count('!') + ai_response.count('?')
            
            if "Max FPS" in ai_response or "max fps" in ai_response.lower():
                print("✓ AI identifies as Max FPS")
            else:
                print("✗ AI does NOT identify as Max FPS")
            
            if "[LOOK:" in ai_response:
                print("✓ AI uses head movements")
            else:
                print("✗ AI does NOT use head movements")
            
            if sentence_count <= 3:
                print(f"✓ Response is brief ({sentence_count} sentences)")
            else:
                print(f"⚠ Response is long ({sentence_count} sentences) - should be 1-2")
            
        else:
            print(f"✗ API Error: {response.status_code}")
            print(response.text)
            
    except requests.exceptions.ConnectionError:
        print("✗ Cannot connect to Ollama!")
        print("   Make sure Ollama is running: ollama serve")
    except Exception as e:
        print(f"✗ Error: {e}")
    
    print("\n" + "="*70)
    print("END OF DIAGNOSTIC TEST")
    print("="*70)

if __name__ == "__main__":
    test_system_prompt()
