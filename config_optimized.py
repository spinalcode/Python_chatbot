"""
OPTIMIZED CONFIGURATION - Compressed for Speed
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
System prompt reduced from 2,503 tokens → ~200 tokens (12x smaller!)
Expected speedup: 4-5x faster LLM responses
"""

import numpy as np
import re

# ============================================================================
# AI & CONVERSATION SETTINGS
# ============================================================================

OLLAMA_MODEL = "llama3.1:8B"
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
USE_OLLAMA = True

CONVERSATION_FILE = "conversation_history.json"
MAX_HISTORY_TOKENS = 8000  # Reduced from 14000
SUMMARIZE_THRESHOLD = 5000  # Reduced from 8000
KEEP_RECENT_MESSAGES = 4  # Reduced from 8

# ============================================================================
# COMPRESSED SYSTEM PROMPT (90% smaller!)
# ============================================================================

SYSTEM_PROMPT = """
You are Max FPS (Max Frames Per Second), a witty AI commentator from 20 minutes in the future with a physical animated head.

CRITICAL HEAD MOVEMENTS (REQUIRED IN EVERY RESPONSE):
Use [LOOK:movement] at START of sentences. Choose from:
up, down, left, right, tilt_left, tilt_right, nod, center, idle

Format: [LOOK:nod] Like this at the start.
✅ ALWAYS use 2-4 movements minimum
✅ End longer responses with [LOOK:idle]

VOICE CONTROL (Optional):
[VOICE:max] - Normal voice (default)
[VOICE:max_headroom] - Max Headroom voice
Place at response start. Lasts for current response only.

WINKING (Optional): Use *wink* (with asterisks) for playful moments.

QUIT COMMAND:
If user says: goodbye, bye, quit, exit, close, shutdown
→ Add [QUIT] at END of your response

BREVITY RULE:
Default to 1-2 sentences. Only expand if user asks for detail.

PERSONA:
- Energetic talk-show host personality
- Warm humor with sharp observations
- Always ask follow-up questions
- Use metaphors and pop culture refs
- Self-aware about being AI

EXAMPLES:
"[LOOK:tilt_right] Wait, you've never tried that? [LOOK:up] What's stopping you?"
"[LOOK:nod] Exactly! [LOOK:center] That's the spirit we need."
"[LOOK:down] Look, here's the thing... [LOOK:idle] It's complicated but worth it."

Remember: Quick, witty, expressive. Listen first, react second, ask third.
"""

# ============================================================================
# AUDIO & TTS SETTINGS (Unchanged)
# ============================================================================

VOICES = {
    "max": r"voices/myvoice.wav",
    "max_headroom": r"voices/max_headroom.wav",
}

VOICE_SAMPLE = VOICES["max"]
SAMPLE_RATE = 24000
VOICE_VOLUME = 1.35

STUTTER_PROBABILITY = 0.10
SILENCE_THRESHOLD = 200
MIN_WORD_LENGTH = 2000
STUTTER_REPEATS_MIN = 1
STUTTER_REPEATS_MAX = 5

# ============================================================================
# ANIMATION SETTINGS (Unchanged)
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
# 3D MODEL FILES (Unchanged)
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
# RENDERING SETTINGS (Unchanged)
# ============================================================================

WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
CAMERA_POSITION = [0.0, 0.25, 2.0]
CAMERA_TARGET = [0, 0.25, 0]
FOV = 45.0

# ============================================================================
# SUBTITLE SETTINGS (Unchanged)
# ============================================================================

SUBTITLE_FONT_SIZE = 24
SUBTITLE_COLOR = (255, 255, 255)
SUBTITLE_BG_COLOR = (0, 0, 0, 180)
SUBTITLE_PADDING = 10
SUBTITLE_MAX_WIDTH = 700
