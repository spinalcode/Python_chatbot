#!/usr/bin/env python3
"""
GPU & OLLAMA DIAGNOSTIC
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Check what's using your GPU and verify Ollama configuration.
"""

import subprocess
import requests
import json
import time

def run_command(cmd):
    """Run a command and return output."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        return result.stdout.strip()
    except Exception as e:
        return f"Error: {e}"

def check_nvidia_smi():
    """Check GPU usage with nvidia-smi."""
    print("\n" + "="*70)
    print("GPU STATUS (nvidia-smi)")
    print("="*70)
    
    output = run_command("nvidia-smi")
    if "NVIDIA-SMI" in output:
        print(output)
    else:
        print("❌ nvidia-smi not found or no NVIDIA GPU detected")
    
    print("\n" + "="*70)
    print("GPU PROCESS LIST")
    print("="*70)
    process_output = run_command("nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv")
    print(process_output)

def check_ollama_status():
    """Check Ollama server status."""
    print("\n" + "="*70)
    print("OLLAMA STATUS")
    print("="*70)
    
    try:
        # Check if server is running
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            print("✓ Ollama server is running")
            models = response.json().get('models', [])
            print(f"✓ {len(models)} models available:")
            for model in models:
                print(f"  - {model['name']}")
        else:
            print(f"❌ Ollama server returned status {response.status_code}")
    except requests.exceptions.ConnectionError:
        print("❌ Ollama server is NOT running")
        print("   Run: ollama serve")
    except Exception as e:
        print(f"❌ Error checking Ollama: {e}")

def check_loaded_models():
    """Check which models are currently loaded in VRAM."""
    print("\n" + "="*70)
    print("LOADED MODELS (in VRAM)")
    print("="*70)
    
    try:
        response = requests.get("http://localhost:11434/api/ps", timeout=5)
        if response.status_code == 200:
            running = response.json().get('models', [])
            if running:
                print(f"✓ {len(running)} model(s) currently loaded:")
                for model in running:
                    name = model.get('name', 'unknown')
                    size = model.get('size', 0) / (1024**3)  # Convert to GB
                    print(f"  - {name} ({size:.2f} GB)")
            else:
                print("⚠️  No models currently loaded in VRAM")
                print("   First request will be SLOW while model loads!")
        else:
            print(f"❌ Could not check loaded models (status {response.status_code})")
    except Exception as e:
        print(f"❌ Error: {e}")

def test_llm_speed():
    """Test LLM response speed."""
    print("\n" + "="*70)
    print("LLM SPEED TEST")
    print("="*70)
    
    try:
        print("Testing llama3.1:8b with simple prompt...")
        
        start = time.time()
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "llama3.1:8b",
                "prompt": "Say hello in 3 words",
                "stream": False
            },
            timeout=30
        )
        total_time = time.time() - start
        
        if response.status_code == 200:
            data = response.json()
            print(f"✓ Response: {data.get('response', 'N/A')}")
            print(f"✓ Total time: {total_time:.3f}s")
            
            if total_time < 2:
                print("  🚀 FAST! GPU is working well!")
            elif total_time < 5:
                print("  ⚠️  Acceptable, but could be faster")
            else:
                print("  🐌 SLOW! Something is wrong!")
                print("     Possible causes:")
                print("     - Model not loaded in VRAM (first request)")
                print("     - Ollama using CPU instead of GPU")
                print("     - GPU busy with other processes (TTS)")
        else:
            print(f"❌ Error: HTTP {response.status_code}")
            
    except Exception as e:
        print(f"❌ Error: {e}")

def check_ollama_env():
    """Check Ollama environment variables."""
    print("\n" + "="*70)
    print("OLLAMA ENVIRONMENT")
    print("="*70)
    
    import os
    env_vars = [
        'OLLAMA_HOST',
        'OLLAMA_ORIGINS',
        'OLLAMA_MODELS',
        'OLLAMA_NUM_GPU',
        'OLLAMA_NUM_THREAD',
        'OLLAMA_DEBUG',
    ]
    
    for var in env_vars:
        value = os.environ.get(var, 'Not set')
        print(f"{var:20} = {value}")

def main():
    print("\n" + "="*70)
    print("CHATBOT PERFORMANCE DIAGNOSTIC")
    print("="*70)
    print("Checking GPU, Ollama, and TTS status...")
    
    check_nvidia_smi()
    check_ollama_status()
    check_loaded_models()
    check_ollama_env()
    test_llm_speed()
    
    print("\n" + "="*70)
    print("RECOMMENDATIONS")
    print("="*70)
    
    print("""
1. CHECK GPU USAGE:
   Look at the nvidia-smi output above. You should see:
   - GPU Utilization: 50-100% when responding
   - Memory Usage: ~8-10GB for llama3.1:8b + XTTS
   
   If GPU usage is 0% → Ollama is using CPU (VERY SLOW!)
   
2. PRELOAD THE MODEL:
   Run this in a separate terminal BEFORE starting chatbot:
   
   ollama run llama3.1:8b "test"
   
   This loads the model into VRAM so first response is fast.

3. CHECK FOR GPU CONFLICTS:
   If TTS (Python process) is using 8GB and Ollama needs 8GB,
   your 24GB 4090 should be fine. But check nvidia-smi to confirm.

4. ENABLE GPU FOR OLLAMA:
   If Ollama is using CPU, set this environment variable:
   
   Windows CMD:
   set CUDA_VISIBLE_DEVICES=0
   ollama serve
   
   Or restart Ollama service to pick up GPU.

5. REDUCE TTS MEMORY:
   XTTS v2 uses ~4-6GB VRAM. If GPU is full, TTS could be
   forcing Ollama to use CPU. Consider using a lighter TTS model.
"""
    )

if __name__ == "__main__":
    main()
