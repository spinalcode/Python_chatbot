#!/usr/bin/env python3
"""
ULTIMATE ENHANCED CHATBOT v2.0
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Features:
✓ Concurrent streaming (speaks while generating)
✓ Real-time GUI updates (sentences appear as they're spoken)
✓ Subtitles in 3D window (shows current speech)
✓ llama3.1:latest (full quality model)
✓ Maximum context settings
✓ Performance monitoring

Perfect for comparing streaming performance vs phi4:14b!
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
import audio_pipeline_enhanced  # This patches audio_pipeline with enhancements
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
    print("[OLLAMA] Server started automatically.")
except Exception as e:
    print(f"[OLLAMA] Could not start server: {e}")

def extract_complete_sentences(text_buffer):
    """
    Extract complete sentences from streaming buffer.
    Returns: (complete_sentences_list, remaining_buffer)
    """
    pattern = r'([^.!?]*[.!?]+)'
    matches = re.findall(pattern, text_buffer)
    
    if not matches:
        return [], text_buffer
    
    complete_text = ''.join(matches)
    remaining = text_buffer[len(complete_text):].lstrip()
    
    return matches, remaining

def get_ai_response_enhanced(user_message: str, gui_queue: queue_module.Queue) -> tuple:
    """
    Enhanced concurrent streaming with GUI updates and automatic subtitles.
    
    Features:
    - Streams response word-by-word from AI
    - Sends complete sentences to TTS immediately
    - Updates GUI in real-time as sentences are spoken
    - Shows subtitles automatically (handled by audio_pipeline_enhanced)
    - Applies pronunciation fixes
    - Performance monitoring
    
    Args:
        user_message: User's input
        gui_queue: Queue for GUI updates
    
    Returns: (full_response, should_quit)
    """
    if not USE_OLLAMA:
        return user_message, False
    
    try:
        messages = build_messages_for_chat_api()
        messages.append({"role": "user", "content": user_message})
        
        prompt_tokens = sum(len(msg['content']) // 4 for msg in messages)
        print(f"\n{'='*70}")
        print(f"[OLLAMA] Model: {OLLAMA_MODEL}")
        print(f"[OLLAMA] Context: ~{prompt_tokens} tokens")
        print(f"{'='*70}")
        
        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": 0.5,
                "top_p": 0.7,
                "num_ctx": 4096,  # FIXED: Reduced from 10000 for much faster responses (matches mini.py speed)
                "num_predict": 256,  # response length
                "num_thread": 16,   # Use all threads
                "repeat_penalty": 1.1,
                "top_k": 40,
            }
        }
        
        print(f"[OLLAMA] 🌊 Streaming with concurrent speech + subtitles...")
        start_time = time.time()
        
        response = requests.post(OLLAMA_CHAT_URL, json=payload, stream=True, timeout=120)
        
        if response.status_code == 200:
            full_response = ""
            text_buffer = ""
            first_sentence_time = None
            sentence_count = 0
            
            # Voice persistence across streaming
            persistent_voice_name = "max"  # Track voice changes across sentences
            
            # Performance tracking
            times = {
                "first_word": None,
                "first_sentence": None,
                "sentences": []
            }
            
            # Process each chunk
            for line in response.iter_lines():
                if line:
                    try:
                        chunk_data = json.loads(line)
                        
                        if "message" in chunk_data:
                            content = chunk_data["message"].get("content", "")
                            if content:
                                full_response += content
                                text_buffer += content
                                
                                # Track first word
                                if times["first_word"] is None and full_response.strip():
                                    times["first_word"] = time.time() - start_time
                                    print(f"[OLLAMA] ⚡ First word: {times['first_word']:.3f}s")
                                
                                # Check for complete sentences
                                complete_sentences, text_buffer = extract_complete_sentences(text_buffer)
                                
                                # Process each complete sentence
                                for sentence in complete_sentences:
                                    sentence = sentence.strip()
                                    if sentence:
                                        # VOICE PERSISTENCE FIX: Check if this sentence has a voice tag
                                        voice_match = re.search(r'\[VOICE:(\w+)\]', sentence)
                                        if voice_match:
                                            persistent_voice_name = voice_match.group(1)
                                            print(f"[VOICE] 🎭 Detected voice change to: {persistent_voice_name}")
                                        
                                        # If no voice tag but we're in a non-default voice, add the tag
                                        # This ensures voice persists across streaming sentences
                                        elif persistent_voice_name != "max":
                                            sentence = f"[VOICE:{persistent_voice_name}] " + sentence
                                            print(f"[VOICE] 🔁 Persisting {persistent_voice_name} voice")
                                        
                                        sentence_count += 1
                                        sentence_time = time.time() - start_time
                                        times["sentences"].append(sentence_time)
                                        
                                        # Track first sentence
                                        if times["first_sentence"] is None:
                                            times["first_sentence"] = sentence_time
                                            print(f"[OLLAMA] 🎤 First sentence: {times['first_sentence']:.3f}s")
                                            print(f"[OLLAMA] 🎭 '{sentence[:60]}...'")
                                        
                                        # Send to TTS immediately
                                        speak_text(sentence)
                                        
                                        # Update GUI
                                        gui_queue.put(("sentence", sentence))
                                        
                                        print(f"[STREAM] #{sentence_count} @ {sentence_time:.2f}s: '{sentence[:50]}...'")
                        
                        # Check if done
                        if chunk_data.get("done", False):
                            # Send any remaining text
                            if text_buffer.strip():
                                sentence_count += 1
                                sentence_time = time.time() - start_time
                                times["sentences"].append(sentence_time)
                                
                                print(f"[STREAM] Final fragment: '{text_buffer[:60]}...'")
                                speak_text(text_buffer.strip())
                                gui_queue.put(("sentence", text_buffer.strip()))
                            
                            # CRITICAL: Give TTS queue a moment to start processing
                            # Without this, program might exit before speech begins
                            time.sleep(0.2)
                            break
                            
                    except json.JSONDecodeError:
                        continue
            
            total_time = time.time() - start_time
            
            # Performance report
            print(f"\n{'='*70}")
            print(f"[PERFORMANCE REPORT]")
            print(f"{'='*70}")
            print(f"  Model: {OLLAMA_MODEL}")
            print(f"  Response length: {len(full_response)} chars")
            print(f"  Sentences streamed: {sentence_count}")
            print(f"  Time to first word: {times['first_word']:.3f}s" if times['first_word'] else "  Time to first word: N/A")
            print(f"  Time to first sentence: {times['first_sentence']:.3f}s" if times['first_sentence'] else "  Time to first sentence: N/A")
            print(f"  Total generation time: {total_time:.2f}s")
            
            if times['first_sentence']:
                improvement = (1 - times['first_sentence'] / total_time) * 100
                print(f"  Perceived speed improvement: {improvement:.0f}%")
            
            print(f"{'='*70}\n")
            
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
                print("[OLLAMA] 🚪 Conversation ending")
                full_response = full_response.replace("[QUIT]", "").replace("[quit]", "").strip()
            
            return full_response, should_quit
            
        else:
            print(f"[OLLAMA] ⚠️ Error {response.status_code}")
            return "[LOOK:down] Connection issues.", False
            
    except requests.exceptions.ConnectionError:
        return "[LOOK:tilt_left] Can't connect! Start Ollama.", False
    except requests.exceptions.Timeout:
        return "[LOOK:down] Timed out. Try again?", False
    except Exception as e:
        print(f"[OLLAMA] ⚠️ Error: {e}")
        import traceback
        traceback.print_exc()
        return "[LOOK:tilt_right] Something broke.", False

def main():
    """Main program loop."""
    global running
    
    load_conversation_history()
    
    print("\n" + "="*70)
    print("ENHANCED CHATBOT v2.0 - ULTIMATE EDITION")
    print("="*70)
    print(f"Model: {OLLAMA_MODEL}")
    print(f"Features: Concurrent streaming + GUI updates + Subtitles")
    print(f"Max context: {MAX_HISTORY_TOKENS} tokens")
    print(f"Recent messages: {KEEP_RECENT_MESSAGES}")
    print("="*70 + "\n")
    
    print("[STARTUP] Starting audio pipeline...")
    start_audio_pipeline()
    
    print("[STARTUP] Starting render engine...")
    render_thread = start_render_thread()
    
    print("[STARTUP] Starting autonomous movements...")
    autonomous_thread = start_autonomous_movement_worker()
    
    print("[STARTUP] Starting GUI...")
    gui_thread = threading.Thread(target=create_input_window, args=(input_queue, bot_response_queue), daemon=True)
    gui_thread.start()
    
    print("\n✨ AI Chatbot Ready!")
    print("🎤 Bot speaks WHILE generating")
    print("💬 GUI updates in REAL-TIME")
    print("📺 Subtitles show in 3D window")
    print("🤖 AI-driven boredom (chooses its own wait times!)\n")
    
    # Enable boredom system
    enable_boredom_system()
    
    # Load boredom state from previous session (if any)
    load_boredom_state()
    
    # Check if bot was shut down by boredom last time and complain if so
    complaint = get_startup_complaint()
    if complaint:
        print("[STARTUP] 😤 Bot has a complaint about last shutdown...")
        time.sleep(1)  # Brief pause before complaining
        speak_text(complaint)
        bot_response_queue.put(("sentence", complaint))
        bot_response_queue.put(("complete", None))
        
        # Wait for complaint to finish
        wait_for_all_speech()
        
        time.sleep(0.5)  # Brief pause after complaining
    
    # NOW reset boredom timer (after any startup complaint)
    reset_boredom_timer()
    
    try:
        while running:
            try:
                # Check for boredom BEFORE waiting for input
                should_act, urgency, message, wait_time = should_grab_attention()
                
                if should_act:
                    if urgency == "shutdown":
                        print("[BOREDOM] 😴 User is completely inactive - shutting down")
                        mark_shutdown_by_boredom()  # Mark this shutdown as boredom-induced
                        speak_text("[LOOK:down] Guess you're not coming back. [LOOK:center] Powering down. Goodbye! [QUIT]")
                        wait_for_all_speech()  # Ensure goodbye is spoken
                        running = False
                        break
                    else:
                        # Get user's attention
                        print(f"[BOREDOM] 👋 Attention attempt #{urgency}")
                        stats = get_boredom_stats()
                        print(f"[BOREDOM] AI waited {wait_time}s before attempting (mood: {stats['ai_mood']})")
                        print(f"[BOREDOM] Stats: idle={stats['idle_time']:.0f}s, attempts={stats['attention_attempts']}")
                        
                        # Speak the AI-generated message
                        speak_text(message)
                        
                        # Also show in GUI
                        bot_response_queue.put(("sentence", message))
                        bot_response_queue.put(("complete", None))
                        
                        # Wait for speech to finish
                        wait_for_all_speech()
                        
                        # Update timer to NOW (so next wait starts fresh) but DON'T reset attempts!
                        # This ensures the bot waits the full duration before next attempt
                        update_timer_without_reset()
                        
                        # Give user time to respond
                        time.sleep(1.0)
                        continue
                
                user_text = input_queue.get(timeout=0.1)
                
                # Detect explicit quit commands
                user_lower = user_text.lower().strip()
                quit_words = {"quit", "exit", "shutdown", "bye", "goodbye"}
                if user_lower in quit_words:
                    speak_text("[LOOK:nod] Okay, shutting down. Goodbye!")
                    wait_for_all_speech()  # Ensure goodbye is spoken
                    running = False
                    break
                
                # Detect quit hints (if AI doesn't catch them)
                quit_hints = ["close down", "shut down", "gotta go", "need to go", "i'll come back", 
                              "talk later", "see you later", "catch you later"]
                if any(hint in user_lower for hint in quit_hints):
                    print("[MAIN] User hinted at quitting - AI should issue [QUIT]")
                
                # Generate response (will add current user_text to context internally)
                bot_response, should_quit = get_ai_response_enhanced(
                    user_text, 
                    bot_response_queue
                )
                
                # Add both messages to history AFTER response generation
                add_to_history("user", user_text)
                add_to_history("assistant", bot_response)
                trim_history_to_fit(MAX_HISTORY_TOKENS)
                
                # Save after each exchange so it persists across sessions!
                save_conversation_history()
                
                # Wait for all speech to finish BEFORE checking quit or resetting timer
                # This ensures even short responses get fully spoken
                wait_for_all_speech()
                
                # NOW reset boredom timer - user is active AND bot has finished speaking!
                reset_boredom_timer()
                
                if should_quit:
                    print("[MAIN] Conversation ending (all speech completed)...")
                    running = False
                    break
                
            except queue_module.Empty:
                continue
                
    except KeyboardInterrupt:
        print("\n[MAIN] Keyboard interrupt")
        running = False
    finally:
        print("[MAIN] Shutting down...")
        save_conversation_history()
        print("✓ Goodbye!")

if __name__ == "__main__":
    main()
