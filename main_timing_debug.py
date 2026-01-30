#!/usr/bin/env python3
"""
TIMING DEBUG VERSION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Minimal debug output with precise timestamps to isolate bottlenecks:
- LLM response time
- TTS generation time
- Audio playback time
"""

import os
import threading
import time
import queue as queue_module
import requests
import subprocess
from datetime import datetime
import re
import json

from config_enhanced import *
from audio_pipeline import start_audio_pipeline, speak_text, is_speaking, wait_for_all_speech
import audio_pipeline_enhanced
from render_engine import start_render_thread
from gui_window_enhanced import create_input_window
from conversation_memory_optimized import (
    load_conversation_history,
    save_conversation_history,
    add_to_history,
    build_messages_for_chat_api,
    trim_history_to_fit
)
from head_controller import start_autonomous_movement_worker
from boredom_system_ai import (
    reset_boredom_timer,
    should_grab_attention,
    enable_boredom_system,
    get_boredom_stats,
    mark_shutdown_by_boredom,
    get_startup_complaint,
    update_timer_without_reset,
    load_boredom_state
)

running = True
input_queue = queue_module.Queue()
bot_response_queue = queue_module.Queue()

try:
    subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
except Exception as e:
    pass

def get_timestamp():
    """Get current time as HH:MM:SS.mmm"""
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]

def extract_complete_sentences(text_buffer):
    """Extract complete sentences from streaming buffer."""
    pattern = r'([^.!?]*[.!?]+)'
    matches = re.findall(pattern, text_buffer)
    
    if not matches:
        return [], text_buffer
    
    complete_text = ''.join(matches)
    remaining = text_buffer[len(complete_text):].lstrip()
    
    return matches, remaining

def get_ai_response_enhanced(user_message: str, gui_queue: queue_module.Queue) -> tuple:
    """
    Enhanced streaming with TIMING FOCUS.
    Clean output showing only critical timing information.
    """
    if not USE_OLLAMA:
        return user_message, False
    
    try:
        messages = build_messages_for_chat_api()
        messages.append({"role": "user", "content": user_message})
        
        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": 0.5,
                "top_p": 0.7,
                "num_ctx": 4096,
                "num_predict": -1,
                "num_thread": -1,
                "repeat_penalty": 1.1,
                "top_k": 40,
            }
        }
        
        # ═══════════════════════════════════════════════════════════
        # TIMING CHECKPOINT 1: Request sent to LLM
        # ═══════════════════════════════════════════════════════════
        request_time = time.time()
        print(f"\n[{get_timestamp()}] ⏱️  REQUEST → LLM")
        
        response = requests.post(OLLAMA_CHAT_URL, json=payload, stream=True, timeout=120)
        
        if response.status_code == 200:
            full_response = ""
            text_buffer = ""
            sentence_count = 0
            
            # Voice persistence
            persistent_voice_name = "max"
            
            # Timing trackers
            first_token_received = None
            first_sentence_complete = None
            first_tts_sent = None
            llm_complete_time = None
            
            # Process each chunk
            for line in response.iter_lines():
                if line:
                    try:
                        chunk_data = json.loads(line)
                        
                        if "message" in chunk_data:
                            content = chunk_data["message"].get("content", "")
                            if content:
                                # ═══════════════════════════════════════════════════════════
                                # TIMING CHECKPOINT 2: First token received from LLM
                                # ═══════════════════════════════════════════════════════════
                                if first_token_received is None:
                                    first_token_received = time.time()
                                    elapsed = first_token_received - request_time
                                    print(f"[{get_timestamp()}] ⚡ FIRST TOKEN ← LLM ({elapsed:.3f}s latency)")
                                
                                full_response += content
                                text_buffer += content
                                
                                # Check for complete sentences
                                complete_sentences, text_buffer = extract_complete_sentences(text_buffer)
                                
                                # Process each complete sentence
                                for sentence in complete_sentences:
                                    sentence = sentence.strip()
                                    if sentence:
                                        # Voice persistence
                                        voice_match = re.search(r'\[VOICE:(\w+)\]', sentence)
                                        if voice_match:
                                            persistent_voice_name = voice_match.group(1)
                                        elif persistent_voice_name != "max":
                                            sentence = f"[VOICE:{persistent_voice_name}] " + sentence
                                        
                                        sentence_count += 1
                                        
                                        # ═══════════════════════════════════════════════════════════
                                        # TIMING CHECKPOINT 3: First complete sentence
                                        # ═══════════════════════════════════════════════════════════
                                        if first_sentence_complete is None:
                                            first_sentence_complete = time.time()
                                            elapsed = first_sentence_complete - request_time
                                            print(f"[{get_timestamp()}] 📝 FIRST SENTENCE ({elapsed:.3f}s)")
                                        
                                        # ═══════════════════════════════════════════════════════════
                                        # TIMING CHECKPOINT 4: Send to TTS
                                        # ═══════════════════════════════════════════════════════════
                                        tts_send_time = time.time()
                                        if first_tts_sent is None:
                                            first_tts_sent = tts_send_time
                                        
                                        speak_text(sentence)
                                        gui_queue.put(("sentence", sentence))
                                        
                                        tts_queue_time = time.time() - tts_send_time
                                        print(f"[{get_timestamp()}] 🎤 TTS #{sentence_count} queued ({tts_queue_time*1000:.1f}ms)")
                        
                        # Check if done
                        if chunk_data.get("done", False):
                            # ═══════════════════════════════════════════════════════════
                            # TIMING CHECKPOINT 5: LLM finished generating
                            # ═══════════════════════════════════════════════════════════
                            llm_complete_time = time.time()
                            elapsed = llm_complete_time - request_time
                            print(f"[{get_timestamp()}] ✅ LLM COMPLETE ({elapsed:.3f}s total)")
                            
                            # Send any remaining text
                            if text_buffer.strip():
                                sentence_count += 1
                                speak_text(text_buffer.strip())
                                gui_queue.put(("sentence", text_buffer.strip()))
                            
                            time.sleep(0.2)
                            break
                            
                    except json.JSONDecodeError:
                        continue
            
            # ═══════════════════════════════════════════════════════════
            # TIMING SUMMARY
            # ═══════════════════════════════════════════════════════════
            print(f"\n{'─'*60}")
            print(f"TIMING BREAKDOWN:")
            print(f"{'─'*60}")
            if first_token_received:
                print(f"  LLM Latency:        {(first_token_received - request_time):.3f}s")
            if first_sentence_complete:
                print(f"  First Sentence:     {(first_sentence_complete - request_time):.3f}s")
            if llm_complete_time:
                print(f"  LLM Total:          {(llm_complete_time - request_time):.3f}s")
            print(f"  Sentences:          {sentence_count}")
            print(f"  Response length:    {len(full_response)} chars")
            print(f"{'─'*60}")
            
            # ═══════════════════════════════════════════════════════════
            # TIMING CHECKPOINT 6: Wait for TTS/Audio to finish
            # ═══════════════════════════════════════════════════════════
            print(f"[{get_timestamp()}] ⏳ Waiting for TTS/Audio to complete...")
            audio_wait_start = time.time()
            
            if not full_response:
                return "[LOOK:tilt_left] Sorry, got nothing back. Try again?", False
            
            # Signal GUI completion
            gui_queue.put(("complete", None))
            
            # Check for quit
            has_quit_marker = bool(re.search(r'\[QUIT\]', full_response, re.IGNORECASE))
            should_quit = has_quit_marker
            
            user_lower = user_message.lower().strip()
            is_explicit_quit = user_lower in ["quit", "exit", "close", "shutdown", "bye", "goodbye"]
            
            if is_explicit_quit and not should_quit:
                full_response += " [QUIT]"
                should_quit = True
            
            if should_quit:
                full_response = full_response.replace("[QUIT]", "").replace("[quit]", "").strip()
            
            return full_response, should_quit
            
        else:
            print(f"[{get_timestamp()}] ❌ HTTP Error {response.status_code}")
            return "[LOOK:down] Connection issues.", False
            
    except requests.exceptions.ConnectionError:
        return "[LOOK:tilt_left] Can't connect! Start Ollama.", False
    except requests.exceptions.Timeout:
        return "[LOOK:down] Timed out. Try again?", False
    except Exception as e:
        print(f"[{get_timestamp()}] ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return "[LOOK:tilt_right] Something broke.", False

def main():
    """Main program loop."""
    global running
    
    load_conversation_history()
    
    print("\n" + "="*60)
    print("TIMING DEBUG VERSION")
    print("="*60)
    print(f"Model: {OLLAMA_MODEL}")
    print(f"Focus: Isolating bottlenecks with timestamps")
    print("="*60 + "\n")
    
    start_audio_pipeline()
    render_thread = start_render_thread()
    autonomous_thread = start_autonomous_movement_worker()
    
    gui_thread = threading.Thread(target=create_input_window, args=(input_queue, bot_response_queue), daemon=True)
    gui_thread.start()
    
    print("✨ Ready! Watch for timing checkpoints...\n")
    
    enable_boredom_system()
    load_boredom_state()
    
    complaint = get_startup_complaint()
    if complaint:
        speak_text(complaint)
        bot_response_queue.put(("sentence", complaint))
        bot_response_queue.put(("complete", None))
        wait_for_all_speech()
        time.sleep(0.5)
    
    reset_boredom_timer()
    
    try:
        while running:
            try:
                should_act, urgency, message, wait_time = should_grab_attention()
                
                if should_act:
                    if urgency == "shutdown":
                        mark_shutdown_by_boredom()
                        speak_text("[LOOK:down] Guess you're not coming back. [LOOK:center] Powering down. Goodbye! [QUIT]")
                        wait_for_all_speech()
                        running = False
                        break
                    else:
                        speak_text(message)
                        bot_response_queue.put(("sentence", message))
                        bot_response_queue.put(("complete", None))
                        wait_for_all_speech()
                        update_timer_without_reset()
                        time.sleep(1.0)
                        continue
                
                user_text = input_queue.get(timeout=0.1)
                
                # Detect quit
                user_lower = user_text.lower().strip()
                quit_words = {"quit", "exit", "shutdown", "bye", "goodbye"}
                if user_lower in quit_words:
                    speak_text("[LOOK:nod] Okay, shutting down. Goodbye!")
                    wait_for_all_speech()
                    running = False
                    break
                
                # ═══════════════════════════════════════════════════════════
                # USER INPUT - Start timing
                # ═══════════════════════════════════════════════════════════
                print(f"\n[{get_timestamp()}] 👤 USER: {user_text}")
                interaction_start = time.time()
                
                # Generate response
                bot_response, should_quit = get_ai_response_enhanced(
                    user_text, 
                    bot_response_queue
                )
                
                # Add to history
                add_to_history("user", user_text)
                add_to_history("assistant", bot_response)
                trim_history_to_fit(MAX_HISTORY_TOKENS)
                save_conversation_history()
                
                # ═══════════════════════════════════════════════════════════
                # TIMING CHECKPOINT 7: Wait for all speech to finish
                # ═══════════════════════════════════════════════════════════
                speech_wait_start = time.time()
                wait_for_all_speech()
                speech_wait_time = time.time() - speech_wait_start
                
                total_interaction_time = time.time() - interaction_start
                
                print(f"[{get_timestamp()}] 🔊 Audio playback complete ({speech_wait_time:.3f}s)")
                print(f"[{get_timestamp()}] 🏁 TOTAL INTERACTION TIME: {total_interaction_time:.3f}s")
                print(f"{'═'*60}\n")
                
                reset_boredom_timer()
                
                if should_quit:
                    running = False
                    break
                
            except queue_module.Empty:
                continue
                
    except KeyboardInterrupt:
        print(f"\n[{get_timestamp()}] Keyboard interrupt")
        running = False
    finally:
        print(f"[{get_timestamp()}] Shutting down...")
        save_conversation_history()
        print("✓ Goodbye!")

if __name__ == "__main__":
    main()
