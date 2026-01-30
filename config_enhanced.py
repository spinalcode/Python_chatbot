"""
Enhanced configuration - Full quality with llama3.1:latest
For comparison testing of concurrent streaming
"""

import numpy as np
import re

# ============================================================================
# AI & CONVERSATION SETTINGS
# ============================================================================

OLLAMA_MODEL = "llama3.1:8B"  # Back to full model for quality comparison
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
USE_OLLAMA = True

CONVERSATION_FILE = "conversation_history.json"
MAX_HISTORY_TOKENS = 14000  # Back to maximum
SUMMARIZE_THRESHOLD = 8000  # Back to higher threshold
KEEP_RECENT_MESSAGES = 8  # Back to more messages for better context

# ============================================================================
# STREAMLINED SYSTEM PROMPT (Still compressed for speed)
# ============================================================================

SYSTEM_PROMPT = """You are Max FPS, a witty AI with an animated head.

HEAD MOVEMENTS (REQUIRED - use 2+ per response):
[LOOK:up/down/left/right/tilt_left/tilt_right/nod/center/idle]
Place at START of sentences: [LOOK:nod] Like this.

VOICE (optional): [VOICE:max] or [VOICE:max_headroom]
WINK (optional): *wink*
QUIT: Add [QUIT] at end if user says goodbye/quit/exit

STYLE: 1-2 sentences, witty, ask follow-ups.

EXAMPLES:
"[LOOK:nod] Got it! [LOOK:up] What's next?"
"[LOOK:tilt_right] Really? [LOOK:center] Tell me more."
"""

# ============================================================================
# AUDIO & TTS SETTINGS
# ============================================================================

# Voice samples - add more voices here!
VOICES = {
    "max": r"voices/myvoice.wav",        # Default Max FPS voice
    "max_headroom": r"voices/max_headroom.wav",    # Max Headroom
}

VOICE_SAMPLE = VOICES["max"]  # Default voice
SAMPLE_RATE = 24000
VOICE_VOLUME = 1.35

STUTTER_PROBABILITY = 0.10
SILENCE_THRESHOLD = 200
MIN_WORD_LENGTH = 2000
STUTTER_REPEATS_MIN = 1
STUTTER_REPEATS_MAX = 5

# ============================================================================
# ANIMATION SETTINGS
# ============================================================================

BLINK_MIN_INTERVAL = 0.01
BLINK_MAX_INTERVAL = 5.0
BLINK_CLOSED_DURATION = 0.08
BLINK_FRAME_DURATION = 0.016
BLINK_VARIATION = True

IDLE_TIMEOUT = 999999

HEAD_MOVEMENTS = {
    "center": (0.0, 0.0, 0.0),
    "left": (0.0, np.radians(15), 0.0),
    "right": (0.0, np.radians(-15), 0.0),
    "up": (np.radians(5), 0.0, 0.0),
    "down": (np.radians(-5), 0.0, 0.0),
    "tilt_left": (0.0, 0.0, np.radians(10)),
    "tilt_right": (0.0, 0.0, np.radians(-10)),
    "nod": (np.radians(-10), 0.0, 0.0),
    "idle": None,
}

IDLE_MOTION_SAMPLES = [
    (np.radians(x), np.radians(z), np.radians(y))
    for x, y, z in [
        (0.53, -3.85, -0.90), (-1.30, 0.82, -3.24), (0.78, 1.27, -7.75),
        (-1.48, 1.87, -6.10), (0.15, -0.44, -14.03), (0.46, 0.58, -15.05),
        (-1.19, 2.33, -7.63), (0.48, 1.19, -1.65), (0.36, -0.44, -13.94),
        (-0.30, 0.95, -2.97), (0.04, -0.48, -4.12), (-0.35, 0.24, -2.93),
    ]
]

# ============================================================================
# 3D MODEL FILES
# ============================================================================

MODEL_FILES = [
    "models/head.glb",
    "models/neck.glb",
    "models/shoulders.glb",
    "models/headband.glb",
    "models/mouth_01.glb",
    "models/eye_r.glb",
    "models/eye_l.glb",
]

# ============================================================================
# RENDERING SETTINGS
# ============================================================================

WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
CAMERA_POSITION = [0.0, 0.25, 2.0]
CAMERA_TARGET = [0, 0.25, 0]
FOV = 45.0

# ============================================================================
# SUBTITLE SETTINGS (NEW!)
# ============================================================================

SUBTITLE_FONT_SIZE = 24
SUBTITLE_COLOR = (255, 255, 255)  # White
SUBTITLE_BG_COLOR = (0, 0, 0, 180)  # Semi-transparent black
SUBTITLE_PADDING = 10
SUBTITLE_MAX_WIDTH = 700  # Maximum width of subtitle box
