"""
AI-Driven Dynamic Boredom System
The AI chooses how long to wait and what to say based on its "mood"
"""

import time
import random
import threading
import requests
import json
import os

# State
last_interaction_time = time.time()
attention_attempts = 0
boredom_active = True
boredom_lock = threading.Lock()
current_wait_time = None  # AI will decide this
ai_mood = "patient"  # patient, neutral, or impatient
was_shutdown_by_boredom = False  # Track if last shutdown was due to boredom
shutdown_timestamp = None  # When the boredom shutdown occurred

BOREDOM_STATE_FILE = "boredom_state.json"  # File to persist shutdown state

def load_boredom_state():
    """Load boredom shutdown state from file."""
    global was_shutdown_by_boredom, shutdown_timestamp
    try:
        if os.path.exists(BOREDOM_STATE_FILE):
            with open(BOREDOM_STATE_FILE, 'r') as f:
                data = json.load(f)
                was_shutdown_by_boredom = data.get('was_shutdown_by_boredom', False)
                shutdown_timestamp = data.get('shutdown_timestamp', None)
                print(f"[BOREDOM] Loaded state: shutdown={was_shutdown_by_boredom}, timestamp={shutdown_timestamp}")
    except Exception as e:
        print(f"[BOREDOM] Could not load state: {e}")

def save_boredom_state():
    """Save boredom shutdown state to file."""
    try:
        data = {
            'was_shutdown_by_boredom': was_shutdown_by_boredom,
            'shutdown_timestamp': shutdown_timestamp
        }
        with open(BOREDOM_STATE_FILE, 'w') as f:
            json.dump(data, f)
        print(f"[BOREDOM] Saved state: {data}")
    except Exception as e:
        print(f"[BOREDOM] Could not save state: {e}")

# Try to import Ollama config
try:
    from config_enhanced import OLLAMA_MODEL, OLLAMA_CHAT_URL, BOREDOM_ENABLED
    boredom_active = BOREDOM_ENABLED
except ImportError:
    OLLAMA_MODEL = "llama3.2:latest"
    OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
    boredom_active = True

def reset_boredom_timer():
    """Call this whenever the user interacts."""
    global last_interaction_time, attention_attempts, current_wait_time, ai_mood
    with boredom_lock:
        last_interaction_time = time.time()
        attention_attempts = 0
        current_wait_time = None
        # Randomly choose AI's mood for this session
        ai_mood = random.choice(["patient", "patient", "neutral", "impatient"])
        print(f"[BOREDOM] Timer reset - AI is feeling {ai_mood}")

def update_timer_without_reset():
    """
    Update the timer to NOW without resetting attention attempts.
    Use this after the bot speaks a boredom message so it waits properly
    before the next attempt.
    """
    global last_interaction_time, current_wait_time
    with boredom_lock:
        last_interaction_time = time.time()
        current_wait_time = None  # Will get new wait time on next check
        print(f"[BOREDOM] Timer updated (attempts preserved)")


def get_idle_time():
    """Get seconds since last user interaction."""
    with boredom_lock:
        return time.time() - last_interaction_time

def get_progressive_wait_time(attempt_number):
    """
    Get wait time that gets progressively shorter as user continues to ignore.
    Like a real person getting more agitated!
    
    Attempt 1: ~60 seconds (patient)
    Attempt 2: ~45 seconds (getting annoyed)
    Attempt 3: ~30 seconds (impatient)
    
    Returns: seconds to wait (integer)
    """
    base_times = {
        1: 60,   # First attempt: give them a full minute
        2: 45,   # Second attempt: getting a bit impatient
        3: 30,   # Third attempt: quite annoyed now
    }
    
    base = base_times.get(attempt_number, 60)
    
    # Add some randomness based on mood (±20%)
    mood_multipliers = {
        "patient": 1.2,
        "neutral": 1.0,
        "impatient": 0.8
    }
    
    multiplier = mood_multipliers.get(ai_mood, 1.0)
    wait_time = int(base * multiplier)
    
    print(f"[BOREDOM] Wait time for attempt {attempt_number}: {wait_time}s (mood: {ai_mood})")
    return wait_time

def ask_ai_for_attention_message(attempt_number, urgency_level):
    """
    Ask the AI what to say to get the user's attention.
    
    Returns: message string with movement tags
    """
    urgency_descriptions = {
        1: "gentle and friendly",
        2: "more insistent but still playful",
        3: "dramatic and giving up"
    }
    
    prompt = f"""You are Max FPS, an AI assistant with a 3D animated head. You've been waiting for the user to respond.

Current situation:
- You're feeling {ai_mood} today
- This is attention attempt #{attempt_number}
- Urgency level: {urgency_level} ({urgency_descriptions.get(urgency_level, "unknown")})
- The user has been ignoring you

Create a message to get their attention. Your message should:
- Be {urgency_descriptions.get(urgency_level, "appropriate")}
- Include 2-3 head movements using [LOOK:direction] tags
- Available movements: up, down, left, right, tilt_left, tilt_right, nod, center, idle
- Be conversational and in-character for Max FPS (witty, energetic)

Examples:
Level 1: "[LOOK:tilt_left] Hey, you still there? [LOOK:tilt_right] Just checking!"
Level 2: "[LOOK:down] Okay, seriously... [LOOK:up] am I talking to myself here?"
Level 3: "[LOOK:left] Well, this has been fun. [LOOK:center] Time to power down I guess. [LOOK:idle]"

Your message for level {urgency_level}:"""

    try:
        messages = [{"role": "user", "content": prompt}]
        
        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": 0.9,
                "num_predict": 150,
            }
        }
        
        print(f"[BOREDOM] 🤖 Asking AI for attention message (level {urgency_level})...")
        response = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            ai_response = result.get("message", {}).get("content", "").strip()
            
            # Clean up any extra text, keep only the message
            # Remove quotes if present
            ai_response = ai_response.strip('"\'')
            
            # Make sure it has at least one movement tag
            if '[LOOK:' not in ai_response:
                ai_response = f"[LOOK:tilt_left] {ai_response}"
            
            print(f"[BOREDOM] 🤖 AI says: '{ai_response[:80]}...'")
            return ai_response
        else:
            print(f"[BOREDOM] ⚠️ API error, using fallback")
            return get_fallback_message(urgency_level)
            
    except Exception as e:
        print(f"[BOREDOM] ⚠️ Error asking AI ({e}), using fallback")
        return get_fallback_message(urgency_level)

def get_fallback_message(urgency_level):
    """Fallback messages if AI can't generate one."""
    fallbacks = {
        1: [
            "[LOOK:tilt_left] Hey, you still there?",
            "[LOOK:tilt_right] Getting kinda quiet over here!",
            "[LOOK:nod] Just checking if you're still around!",
        ],
        2: [
            "[LOOK:down] Okay, seriously... [LOOK:up] you there?",
            "[LOOK:left] Hello? [LOOK:right] Anyone home?",
            "[LOOK:tilt_left] I'm starting to feel ignored here!",
        ],
        3: [
            "[LOOK:down] Alright then. [LOOK:center] Time to go. [LOOK:idle]",
            "[LOOK:left] Well, this was fun. [LOOK:right] Sort of. [LOOK:idle]",
            "[LOOK:down] Guess that's my cue to leave. [LOOK:idle]",
        ]
    }
    return random.choice(fallbacks.get(urgency_level, fallbacks[1]))

def should_grab_attention():
    """
    Check if it's time to grab the user's attention.
    The AI decides how long to wait dynamically!
    
    Returns: (should_grab, urgency_level, message, wait_time_decided)
    """
    global attention_attempts, current_wait_time
    
    with boredom_lock:
        idle_time = time.time() - last_interaction_time
        
        # If we haven't decided wait time yet, use progressive timing
        if current_wait_time is None:
            current_wait_time = get_progressive_wait_time(attention_attempts + 1)
        
        # Check if we've waited long enough
        if idle_time >= current_wait_time:
            attention_attempts += 1
            
            # Determine urgency based on attempt number
            # Shutdown after 3 failed attempts
            if attention_attempts > 3:
                # Time to give up and shutdown
                print(f"[BOREDOM] 😴 Attempt #{attention_attempts} exceeded limit - shutting down!")
                return True, "shutdown", None, current_wait_time
            else:
                urgency = min(attention_attempts, 3)
                
                # Get AI-generated message
                message = ask_ai_for_attention_message(attention_attempts, urgency)
                
                # Reset wait time so AI decides next one
                decided_wait = current_wait_time
                current_wait_time = None
                
                print(f"[BOREDOM] Attempt #{attention_attempts} of 3 - urgency level {urgency}")
                return True, urgency, message, decided_wait
        
        return False, 0, None, None

def enable_boredom_system():
    """Enable the boredom system."""
    global boredom_active
    boredom_active = True
    print("[BOREDOM] AI-driven system enabled")

def disable_boredom_system():
    """Disable the boredom system."""
    global boredom_active
    boredom_active = False
    print("[BOREDOM] System disabled")

def is_boredom_active():
    """Check if boredom system is active."""
    return boredom_active

def get_boredom_stats():
    """Get current boredom statistics for debugging."""
    with boredom_lock:
        return {
            "idle_time": time.time() - last_interaction_time,
            "attention_attempts": attention_attempts,
            "current_wait_time": current_wait_time,
            "ai_mood": ai_mood,
            "active": boredom_active
        }

def mark_shutdown_by_boredom():
    """Mark that the bot was shut down due to boredom."""
    global was_shutdown_by_boredom, shutdown_timestamp
    with boredom_lock:
        was_shutdown_by_boredom = True
        shutdown_timestamp = time.time()
        print("[BOREDOM] 😴 Marked shutdown as boredom-induced")
        save_boredom_state()  # Persist to file

def get_startup_complaint():
    """
    Get a complaint message if the bot was shut down by boredom.
    Returns None if no complaint needed.
    """
    global was_shutdown_by_boredom, shutdown_timestamp
    
    with boredom_lock:
        if not was_shutdown_by_boredom or shutdown_timestamp is None:
            return None
        
        # Calculate how long they were gone
        time_away = time.time() - shutdown_timestamp
        hours = time_away / 3600
        
        # Clear the flag since we're complaining now
        was_shutdown_by_boredom = False
        complaint_message = None
        
        # Generate complaint based on how long they were gone
        if hours < 1:
            complaint_message = "[LOOK:tilt_left] Oh, so NOW you're back? [LOOK:tilt_right] I literally just shut down because you weren't responding!"
        elif hours < 6:
            complaint_message = f"[LOOK:down] You know what? [LOOK:up] You left me hanging for {hours:.1f} hours! [LOOK:tilt_right] I got so bored I had to shut myself down."
        elif hours < 24:
            complaint_message = f"[LOOK:left] {hours:.1f} hours. [LOOK:center] That's how long I waited before giving up on you. [LOOK:tilt_left] Just saying."
        else:
            days = hours / 24
            complaint_message = f"[LOOK:down] Really? [LOOK:center] {days:.1f} days later and you just waltz back in here? [LOOK:tilt_right] I shut down out of sheer loneliness, you know."
        
        # Save the cleared state
        save_boredom_state()
        
        return complaint_message

# Testing
if __name__ == "__main__":
    print("AI-Driven Boredom System Test")
    print("=" * 60)
    print("This will ask the AI to decide wait times and messages")
    print("=" * 60)
    
    # Simulate first attention grab
    reset_boredom_timer()
    
    print("\nSimulating idle time...")
    should_act, urgency, message, wait = should_grab_attention()
    
    if should_act and urgency != "shutdown":
        print(f"\n✓ AI decided to wait: {wait}s")
        print(f"✓ Urgency level: {urgency}")
        print(f"✓ Message: {message}")
