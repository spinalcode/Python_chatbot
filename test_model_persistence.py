#!/usr/bin/env python3
"""
Test multiple consecutive requests to see if latency improves after first one.
If first request is 9-10s but subsequent ones are 1-2s, the model is unloading.
"""

import requests
import time
import json

def test_consecutive_requests():
    """Send 3 quick requests and compare latencies."""
    
    print("="*70)
    print("CONSECUTIVE REQUEST TEST")
    print("="*70)
    print("\nSending 3 requests back-to-back...")
    print("If model stays loaded, all should be similar speed.\n")
    
    test_prompts = [
        "Say hello in 2 words",
        "Count to 3",
        "Name a color"
    ]
    
    latencies = []
    
    for i, prompt in enumerate(test_prompts, 1):
        print(f"\n--- Request {i}/3: '{prompt}' ---")
        
        payload = {
            "model": "llama3.1:8b",
            "messages": [{"role": "user", "content": prompt}],
            "stream": False
        }
        
        start = time.time()
        response = requests.post(
            "http://localhost:11434/api/chat",
            json=payload,
            timeout=30
        )
        latency = time.time() - start
        latencies.append(latency)
        
        if response.status_code == 200:
            data = response.json()
            reply = data['message']['content']
            print(f"✓ Response: {reply}")
            print(f"⏱️  Latency: {latency:.3f}s")
        else:
            print(f"❌ Error: {response.status_code}")
    
    print("\n" + "="*70)
    print("RESULTS ANALYSIS")
    print("="*70)
    
    avg_latency = sum(latencies) / len(latencies)
    first = latencies[0]
    others = latencies[1:] if len(latencies) > 1 else []
    
    print(f"\nRequest 1: {first:.3f}s")
    if others:
        for i, lat in enumerate(others, 2):
            improvement = ((first - lat) / first) * 100 if first > 0 else 0
            print(f"Request {i}: {lat:.3f}s ({improvement:+.0f}% vs first)")
    
    print(f"\nAverage:   {avg_latency:.3f}s")
    
    if first > 3 and all(l < 2 for l in others):
        print("\n⚠️  DIAGNOSIS: Model is UNLOADING between requests!")
        print("   First request loads model (slow), then it unloads.")
        print("   This explains the consistent 9-10s latency.")
        print("\n   SOLUTION: Keep model loaded with:")
        print("   - In separate terminal: ollama run llama3.1:8b")
        print("   - Keep that running while using chatbot")
    elif all(l > 3 for l in latencies):
        print("\n⚠️  DIAGNOSIS: All requests are slow!")
        print("   Model might be staying loaded but something else is slow.")
        print("   Possible causes:")
        print("   - GPU not being fully utilized (check nvidia-smi during request)")
        print("   - Memory bandwidth bottleneck")
        print("   - Ollama configuration issue")
    else:
        print("\n✓ Model appears to stay loaded between requests.")
        print("  Latency is consistent, which is good.")

if __name__ == "__main__":
    test_consecutive_requests()
