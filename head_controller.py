"""
Head movement controller with idle animation and AI control.
"""

import numpy as np
import threading
import time
import queue
import random
import requests
import re
from config_enhanced import *

# Head movement state
idle_rotation = np.array([0.0, 0.0, 0.0], dtype='f4')
idle_target_rotation = np.array([0.0, 0.0, 0.0], dtype='f4')
idle_transition_progress = 1.0
last_idle_update = 0
next_idle_delay = 0
ai_controlled_movement = False
ai_movement_queue = queue.Queue()

# Import audio state
from audio_pipeline import is_playing_event

def get_idle_rotation():
    """Get current idle rotation value."""
    return idle_rotation.copy()

def initialize_idle_animation():
    """Initialize the idle animation with first target."""
    global idle_target_rotation, last_idle_update, next_idle_delay, idle_transition_progress
    idle_target_rotation = get_next_idle_target()
    last_idle_update = time.time()
    next_idle_delay = get_next_idle_delay()
    idle_transition_progress = 0.0
    print("[IDLE] Animation initialized")

def set_head_movement(movement_name: str, duration: float = 2.0, sentence_index: int = None):
    """Queue a head movement command."""
    global ai_controlled_movement
    
    if movement_name == "idle":
        ai_movement_queue.put({"type": "idle", "sentence_index": sentence_index})
        print(f"[HEAD] Return to idle")
        return
    
    if movement_name in HEAD_MOVEMENTS and HEAD_MOVEMENTS[movement_name] is not None:
        ai_movement_queue.put({
            "type": "move",
            "target": np.array(HEAD_MOVEMENTS[movement_name], dtype='f4'),
            "duration": duration,
            "sentence_index": sentence_index
        })
        
        if sentence_index is not None:
            ai_controlled_movement = True
            print(f"[HEAD] ✓ {movement_name} (sentence #{sentence_index})")
        else:
            print(f"[HEAD] ✓ {movement_name} (autonomous)")
    else:
        print(f"[HEAD] ❌ Unknown movement: '{movement_name}'")

def get_next_idle_target():
    """Select random idle pose from motion capture data."""
    return np.array(random.choice(IDLE_MOTION_SAMPLES), dtype='f4')

def get_next_idle_delay():
    """Generate random delay between idle movements."""
    return random.uniform(2.0, 6.0)

def update_idle_animation(delta_time):
    """Update idle head animation with smooth interpolation."""
    global idle_rotation, idle_target_rotation, idle_transition_progress
    global last_idle_update, next_idle_delay, ai_controlled_movement
    
    current_time = time.time()
    
    # Check for AI movement commands
    if not ai_movement_queue.empty():
        movement_cmd = ai_movement_queue.get()
        
        if movement_cmd["type"] == "idle":
            ai_controlled_movement = False
            idle_target_rotation = get_next_idle_target()
            idle_transition_progress = 0.0
            last_idle_update = current_time
            next_idle_delay = get_next_idle_delay()
            print(f"[IDLE] Returning to idle animation")
            return
        elif movement_cmd["type"] == "move":
            idle_target_rotation = movement_cmd["target"]
            idle_transition_progress = 0.0
            last_idle_update = current_time
            next_idle_delay = movement_cmd["duration"]
            target_deg = np.degrees(movement_cmd["target"])
            print(f"[IDLE] AI movement: target={target_deg}")
            return
    
    # Release AI control when movement finishes
    if ai_controlled_movement and idle_transition_progress >= 1.0:
        if current_time - last_idle_update >= next_idle_delay:
            ai_controlled_movement = False
            print(f"[IDLE] AI control released")
            return
    
    # Normal idle animation
    if not ai_controlled_movement and current_time - last_idle_update >= next_idle_delay:
        idle_target_rotation = get_next_idle_target()
        idle_transition_progress = 0.0
        last_idle_update = current_time
        next_idle_delay = get_next_idle_delay()
        target_deg = np.degrees(idle_target_rotation)
        print(f"[IDLE] New target: x={target_deg[0]:.1f}° y={target_deg[1]:.1f}° z={target_deg[2]:.1f}°")
    
    # Smooth interpolation
    if idle_transition_progress < 1.0:
        transition_speed = 0.8 if ai_controlled_movement else 0.3
        idle_transition_progress = min(1.0, idle_transition_progress + delta_time * transition_speed)
        
        t = idle_transition_progress
        if t < 0.5:
            smooth_t = 4 * t * t * t
        else:
            smooth_t = 1 - pow(-2 * t + 2, 3) / 2
        
        idle_rotation = idle_rotation * (1 - smooth_t) + idle_target_rotation * smooth_t

def create_rotation_matrix(rotation):
    """Create 4x4 rotation matrix from euler angles."""
    rx, ry, rz = rotation
    
    Rx = np.array([
        [1, 0, 0, 0],
        [0, np.cos(rx), -np.sin(rx), 0],
        [0, np.sin(rx), np.cos(rx), 0],
        [0, 0, 0, 1]
    ], dtype='f4')
    
    Ry = np.array([
        [np.cos(ry), 0, np.sin(ry), 0],
        [0, 1, 0, 0],
        [-np.sin(ry), 0, np.cos(ry), 0],
        [0, 0, 0, 1]
    ], dtype='f4')
    
    Rz = np.array([
        [np.cos(rz), -np.sin(rz), 0, 0],
        [np.sin(rz), np.cos(rz), 0, 0],
        [0, 0, 1, 0],
        [0, 0, 0, 1]
    ], dtype='f4')
    
    return Rz @ Ry @ Rx

def get_autonomous_movement_from_ai():
    """Ask AI to choose a random head movement."""
    if not USE_OLLAMA:
        return None, 5.0
    
    prompt = """Choose ONE head movement and time delay.

MOVEMENTS: up, down, left, right, tilt_left, tilt_right, nod, center

Format (no other text):
MOVEMENT: [choice]
DELAY: [1-10]

Example:
MOVEMENT: tilt_left
DELAY: 3.5"""
    
    try:
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 1.0, "num_predict": 50}
        }
        
        response = requests.post(OLLAMA_URL, json=payload, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            ai_response = result.get("response", "").strip()
            
            movement_match = re.search(r'MOVEMENT:\s*(\w+)', ai_response, re.IGNORECASE)
            delay_match = re.search(r'DELAY:\s*([0-9.]+)', ai_response, re.IGNORECASE)
            
            if movement_match and delay_match:
                movement = movement_match.group(1).lower()
                delay = float(delay_match.group(1))
                
                if movement in HEAD_MOVEMENTS and HEAD_MOVEMENTS[movement] is not None:
                    delay = max(1.0, min(10.0, delay))
                    return movement, delay
        
        return None, 5.0
    except Exception as e:
        return None, 5.0

def autonomous_movement_worker():
    """Background thread for autonomous movements when idle."""
    global ai_controlled_movement
    
    print("[AUTONOMOUS] Movement system started")
    next_movement_time = time.time() + 3.0
    
    while True:
        current_time = time.time()
        
        if not is_playing_event.is_set() and not ai_controlled_movement and current_time >= next_movement_time:
            movement, delay = get_autonomous_movement_from_ai()
            
            if movement:
                set_head_movement(movement, duration=2.0, sentence_index=None)
            else:
                movements = ['up', 'down', 'left', 'right', 'tilt_left', 'tilt_right', 'nod', 'center']
                movement = random.choice(movements)
                delay = random.uniform(3.0, 8.0)
                set_head_movement(movement, duration=2.0, sentence_index=None)
            
            next_movement_time = current_time + delay
        
        time.sleep(0.5)

def start_autonomous_movement_worker():
    """Start autonomous movement thread."""
    thread = threading.Thread(target=autonomous_movement_worker, daemon=True)
    thread.start()
    return thread
