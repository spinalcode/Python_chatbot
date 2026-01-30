"""
Audio pipeline: TTS generation, stuttering, and playback.
Includes punctuation filtering to prevent speaking marks.
"""

import numpy as np
import sounddevice as sd
import torch
import threading
import time
import queue
import re
import random
from TTS.api import TTS
from config_enhanced import *

# Torch weight loading fix
orig_load = torch.load
def patched_load(*args, **kwargs):
    kwargs['weights_only'] = False
    return orig_load(*args, **kwargs)
torch.load = patched_load

# Load TTS model
print("[TTS] Loading Coqui XTTS v2...")
tts_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2", gpu=torch.cuda.is_available())

# Audio pipeline queues
SENTENCE_QUEUE = queue.Queue()
AUDIO_QUEUE = queue.Queue()
is_playing_event = threading.Event()
mouth_amplitude = 0

current_text_display = ""
current_sentences = []
current_sentence_index = 0
persistent_voice = "max"  # Voice persists across multiple speak_text calls

def get_mouth_amplitude():
    """Get current mouth amplitude value."""
    return mouth_amplitude

def is_speaking():
    """Check if currently speaking."""
    return is_playing_event.is_set()

def has_pending_speech():
    """Check if there's any pending speech (in queue or playing)."""
    return not SENTENCE_QUEUE.empty() or not AUDIO_QUEUE.empty() or is_playing_event.is_set()

def wait_for_all_speech():
    """Wait until all queued speech has finished playing."""
    # Wait for queues to be processed and playback to finish
    max_wait = 60  # Maximum 60 seconds
    waited = 0
    while has_pending_speech() and waited < max_wait:
        time.sleep(0.1)
        waited += 0.1
    
    # Extra safety margin
    if waited < max_wait:
        time.sleep(0.2)

class TextToSpeech:
    def __init__(self, voice=VOICE_SAMPLE):
        self.default_voice = voice
        self.current_voice = voice
        self.sample_rate = SAMPLE_RATE
    
    def set_voice(self, voice_name: str):
        """Switch to a different voice."""
        from config_enhanced import VOICES
        if voice_name in VOICES:
            self.current_voice = VOICES[voice_name]
            print(f"[TTS] 🎭 Switched to '{voice_name}' voice")
        else:
            print(f"[TTS] ⚠️ Unknown voice '{voice_name}', using default")
            self.current_voice = self.default_voice
    
    def synthesize(self, text: str, voice_override: str = None):
        """Generate speech from text, optionally with a different voice."""
        # Use voice override if provided, otherwise use current voice
        voice_to_use = self.current_voice
        if voice_override:
            from config_enhanced import VOICES
            voice_to_use = VOICES.get(voice_override, self.current_voice)
        
        text = self._add_enthusiasm(text)
        print(f"[TTS] Synthesizing: '{text[:50]}...'")
        
        try:
            wav = tts_model.tts(text=text, speaker_wav=voice_to_use, language="en")
            wav_array = np.array(wav, dtype=np.float32)
            
            if np.max(np.abs(wav_array)) > 0:
                wav_array = wav_array / np.max(np.abs(wav_array))
            samples = (wav_array * 32767).astype(np.int16)
            
            return samples, self.sample_rate
        except Exception as e:
            print(f"[TTS ERROR] {e}")
            raise
    
    def _add_enthusiasm(self, text):
        """Add emotional cues for XTTS."""
        if text.count('!') >= 2:
            return text
        
        is_question = text.strip().endswith('?')
        words = text.split()
        
        emphasis_words = ['really', 'very', 'super', 'totally', 'absolutely']
        for i, word in enumerate(words):
            word_lower = word.lower().strip('.,!?;')
            if word_lower in emphasis_words or (i == 0 and random.random() < 0.6):
                words[i] = word.upper()
        
        result = ' '.join(words)
        
        if not is_question and not result.rstrip().endswith('!'):
            result = result.rstrip('.,;') + '!'
        
        return result

def clean_text_for_speech(text: str) -> str:
    """
    Remove/replace punctuation that shouldn't be spoken.
    CRITICAL: Prevents AI from saying "exclamation mark" or "period"
    """
    # FIRST: Remove all movement commands and quit markers
    text = re.sub(r'\[LOOK:\w+\]', '', text)
    text = re.sub(r'\[QUIT\]', '', text, flags=re.IGNORECASE)
    
    # Remove other brackets
    text = text.replace('[', '').replace(']', '')
    text = text.replace('{', '').replace('}', '')
    
    # Keep apostrophes for contractions
    text = text.replace("'", "'")
    
    # Convert symbols to words
    text = text.replace('/', ' or ')
    text = text.replace('&', 'and')
    text = text.replace('@', 'at')
    text = text.replace('#', 'number')
    text = text.replace('$', 'dollars')
    text = text.replace('%', 'percent')
    
    # Remove asterisks and underscores
    text = text.replace('*', '')
    text = text.replace('_', '')
    
    # Handle ellipsis
    text = text.replace('...', '... ')
    
    # CRITICAL: Remove isolated punctuation marks that could be spoken
    # This prevents "period", "comma", "exclamation mark" from being said
    text = re.sub(r'\s+[.!?,;:]+\s+', ' ', text)  # Remove standalone punctuation
    text = re.sub(r'\s+[.!?,;:]+$', '', text)  # Remove trailing punctuation after space
    
    # Clean up multiple spaces
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\s+([.,!?])', r'\1', text)
    
    return text.strip()

def process_text_with_asides(text: str):
    """Split into normal and whispered segments."""
    segments = []
    current_pos = 0
    
    for match in re.finditer(r'\(([^)]+)\)', text):
        if match.start() > current_pos:
            normal_text = text[current_pos:match.start()].strip()
            if normal_text:
                segments.append((normal_text, 1.0))
        
        whisper_text = match.group(1).strip()
        if whisper_text:
            segments.append((whisper_text, 0.35))
        
        current_pos = match.end()
    
    if current_pos < len(text):
        normal_text = text[current_pos:].strip()
        if normal_text:
            segments.append((normal_text, 1.0))
    
    return segments

def detect_word_boundaries(samples, threshold=SILENCE_THRESHOLD, min_silence=800, min_word=MIN_WORD_LENGTH):
    """Detect word boundaries for stuttering."""
    abs_samples = np.abs(samples)
    words = []
    in_word = False
    word_start = 0
    silence_count = 0
    
    for i, val in enumerate(abs_samples):
        if val > threshold:
            if not in_word:
                word_start = i
                in_word = True
                silence_count = 0
        else:
            if in_word:
                silence_count += 1
                if silence_count >= min_silence:
                    if i - word_start >= min_word:
                        words.append((word_start, i - silence_count))
                    in_word = False
                    silence_count = 0
    
    if in_word and len(samples) - word_start >= min_word:
        words.append((word_start, len(samples)))
    
    return words

def stretch_audio(samples, stretch_factor):
    """Stretch audio by interpolation."""
    old_indices = np.arange(len(samples))
    new_len = int(len(samples) * stretch_factor)
    new_indices = np.linspace(0, len(samples) - 1, new_len)
    return np.interp(new_indices, old_indices, samples).astype(samples.dtype)

def create_stutter_for_word(word_samples, repeats=3):
    """Create stuttering effect."""
    out_blocks = []
    for i in range(repeats):
        stretch_factor = 1.0 - i * 0.12
        pitched = stretch_audio(word_samples, stretch_factor)
        out_blocks.append(pitched)
    out_blocks.append(word_samples)
    return np.concatenate(out_blocks)

def apply_random_stutters(samples, word_boundaries):
    """Apply stuttering to random words."""
    result_parts = []
    last_end = 0
    
    for start, end in word_boundaries:
        if start > last_end:
            result_parts.append(samples[last_end:start])
        
        word_samples = samples[start:end]
        
        if random.random() < STUTTER_PROBABILITY:
            repeats = random.randint(STUTTER_REPEATS_MIN, STUTTER_REPEATS_MAX)
            stuttered = create_stutter_for_word(word_samples, repeats)
            result_parts.append(stuttered)
        else:
            result_parts.append(word_samples)
        
        last_end = end
    
    if last_end < len(samples):
        result_parts.append(samples[last_end:])
    
    return np.concatenate(result_parts)

def split_by_punctuation(text: str):
    """Split text into chunks for faster streaming."""
    parts = re.split(r'([.!?,;])', text)
    chunks = []
    current = ""
    
    for part in parts:
        part = part.strip()
        if not part:
            continue
        
        if part in '.!?,;':
            if current:
                current += part
                text_only = ''.join(c for c in current if c.isalnum() or c.isspace())
                if len(text_only.strip()) >= 2:
                    chunks.append(current)
                current = ""
        else:
            current = part
    
    if current:
        text_only = ''.join(c for c in current if c.isalnum() or c.isspace())
        if len(text_only.strip()) >= 2:
            chunks.append(current)
    
    return chunks

def split_sentences_with_movements(text: str):
    """Split text and extract movement and voice tags."""
    global persistent_voice  # Use global voice that persists across calls
    
    sentences = re.split(r'([.!?]+)', text)
    result = []
    current_sentence = ""
    current_voice = persistent_voice  # Start with the persistent voice
    
    for part in sentences:
        if part.strip() in ['.', '!', '?', '!!', '...', '?!']:
            current_sentence += part
            if current_sentence.strip():
                # Extract ALL movement tags from this sentence
                movements = re.findall(r'\[LOOK:(\w+)\]', current_sentence)
                # Use the first movement found, if any
                movement = movements[0] if movements else None
                
                # Extract voice tag (if present, it overrides the current voice)
                voices = re.findall(r'\[VOICE:(\w+)\]', current_sentence)
                if voices:
                    current_voice = voices[0]  # Update voice for this and future sentences
                    persistent_voice = current_voice  # Update global state
                    print(f"[VOICE] Switched to '{current_voice}' (will persist)")
                
                # Remove ALL tags from the sentence
                clean_sentence = re.sub(r'\[LOOK:\w+\]', '', current_sentence)
                clean_sentence = re.sub(r'\[VOICE:\w+\]', '', clean_sentence).strip()
                
                if clean_sentence:  # Only add if there's text left
                    result.append((clean_sentence, movement, current_voice))
                current_sentence = ""
        else:
            current_sentence += part
    
    if current_sentence.strip():
        movements = re.findall(r'\[LOOK:(\w+)\]', current_sentence)
        movement = movements[0] if movements else None
        
        voices = re.findall(r'\[VOICE:(\w+)\]', current_sentence)
        if voices:
            current_voice = voices[0]
            persistent_voice = current_voice  # Update global state
            print(f"[VOICE] Switched to '{current_voice}' (will persist)")
        
        clean_sentence = re.sub(r'\[LOOK:\w+\]', '', current_sentence)
        clean_sentence = re.sub(r'\[VOICE:\w+\]', '', clean_sentence).strip()
        
        if clean_sentence:  # Only add if there's text left
            result.append((clean_sentence, movement, current_voice))
    
    return result

def tts_generator_worker():
    """Worker thread for TTS generation with voice switching support."""
    tts = TextToSpeech(voice=VOICE_SAMPLE)
    
    while True:
        item = SENTENCE_QUEUE.get()
        if item is None:
            AUDIO_QUEUE.put(None)
            break
        
        text, sentence_index, movement, sentence_text, voice = item  # Added voice parameter
        
        # Log voice changes
        if voice != "max":
            print(f"[TTS] 🎤 Using '{voice}' voice for sentence #{sentence_index}")
        
        segments = process_text_with_asides(text)
        
        for seg_idx, (segment_text, volume) in enumerate(segments):
            if not segment_text:
                continue
            
            # CRITICAL: Clean punctuation before synthesis
            segment_text = clean_text_for_speech(segment_text)
            
            if not segment_text:  # Skip if nothing left after cleaning
                continue
            
            chunks = split_by_punctuation(segment_text)
            
            for i, chunk in enumerate(chunks):
                # Use the voice parameter for synthesis
                samples, sample_rate = tts.synthesize(chunk, voice_override=voice)
                
                if volume < 1.0:
                    samples = (samples * volume).astype(np.int16)
                
                word_boundaries = detect_word_boundaries(samples)
                
                if len(word_boundaries) > 0:
                    final_samples = apply_random_stutters(samples, word_boundaries)
                else:
                    final_samples = samples
                
                is_first_chunk = (seg_idx == 0 and i == 0)
                movement_for_chunk = movement if is_first_chunk else None
                
                # Pass sentence_text through to audio queue
                AUDIO_QUEUE.put((final_samples, sample_rate, sentence_index, movement_for_chunk, sentence_text))

def audio_playback_worker():
    """Worker thread for audio playback."""
    global mouth_amplitude, current_sentence_index, current_text_display, current_sentences
    
    # Import here to avoid circular dependency
    from head_controller import set_head_movement
    
    while True:
        item = AUDIO_QUEUE.get()
        if item is None:
            break
        
        samples, sample_rate, sentence_index, movement, sentence_text = item
        
        # Use the sentence text directly from the queue (more reliable than index lookup)
        current_text_display = sentence_text
        
        if movement:
            print(f"[AUDIO] 🎭 Movement: {movement} (sentence #{sentence_index})")
            set_head_movement(movement, duration=2.5, sentence_index=sentence_index)
        
        current_sentence_index = sentence_index
        is_playing_event.set()
        
        samples_float = samples.astype(np.float32) / 32768.0
        samples_float *= VOICE_VOLUME
        samples_float = np.clip(samples_float, -1.0, 1.0)
        
        def audio_callback(outdata, frames, time_info, status):
            global mouth_amplitude
            chunk_start = audio_callback.position
            chunk_end = min(chunk_start + frames, len(samples_float))
            chunk = samples_float[chunk_start:chunk_end]
            
            if len(chunk) > 0:
                # Calculate current chunk amplitude
                amplitude = np.mean(np.abs(chunk)) * 32768
                
                # Update with peak detection but allow gradual decay
                if amplitude > mouth_amplitude:
                    mouth_amplitude = amplitude
                else:
                    # Gradual decay (85% per frame for smooth animation)
                    mouth_amplitude = max(amplitude, mouth_amplitude * 0.85)
                
                if len(chunk) < frames:
                    outdata[:len(chunk), 0] = chunk
                    outdata[len(chunk):, 0] = 0
                else:
                    outdata[:, 0] = chunk
                
                audio_callback.position = chunk_end
            else:
                outdata.fill(0)
                mouth_amplitude = max(0, mouth_amplitude * 0.7)  # Faster decay at end
        
        audio_callback.position = 0
        stream = sd.OutputStream(samplerate=sample_rate, channels=1, callback=audio_callback)
        
        with stream:
            sd.sleep(int(len(samples_float) / sample_rate * 1000))
        
        is_playing_event.clear()
        mouth_amplitude = 0
    
    current_text_display = ""
    current_sentences = []

def speak_text(text: str):
    """Queue text for speech."""
    global current_sentences, persistent_voice
    
    print(f"[SPEECH] Raw text: {text[:100]}...")
    
    # Detect and trigger winks
    if "*wink*" in text.lower() or "😉" in text:
        from render_engine import trigger_wink
        trigger_wink("left", duration=0.4)  # Default to left eye
        # Remove wink markers from text
        text = re.sub(r'\*wink\*', '', text, flags=re.IGNORECASE)
        text = text.replace("😉", "")
    
    # IMPORTANT: Reset voice to default at start of each response
    # Voice should only persist WITHIN a response, not across responses
    # Unless the AI explicitly sets it again
    persistent_voice = "max"
    
    sentences_with_movements = split_sentences_with_movements(text)
    
    if not sentences_with_movements:
        print("[SPEECH] ⚠️ No valid sentences")
        return
    
    current_sentences = [sent for sent, _, _ in sentences_with_movements]  # Now 3-tuple
    
    # DON'T set current_text_display here - let the playback worker handle it!
    # This prevents subtitles from racing through all sentences before speaking starts
    
    movement_count = sum(1 for _, mov, _ in sentences_with_movements if mov is not None)
    voice_changes = {}
    for idx, (_, _, voice) in enumerate(sentences_with_movements):
        if voice != "max":
            voice_changes[idx] = voice
    
    print(f"[SPEECH] 🎭 {movement_count} movements in {len(sentences_with_movements)} sentences")
    if voice_changes:
        print(f"[SPEECH] 🎤 Voice changes: {voice_changes}")
    
    for idx, (sentence, movement, voice) in enumerate(sentences_with_movements):
        if sentence:
            voice_info = f" [VOICE:{voice}]" if voice != "max" else ""
            if movement:
                print(f"[SPEECH]    #{idx}: '{sentence[:40]}...' → {movement}{voice_info}")
            else:
                print(f"[SPEECH]    #{idx}: '{sentence[:40]}...'{voice_info}")
            # Pass sentence, index, movement, sentence_text, AND voice
            SENTENCE_QUEUE.put((sentence, idx, movement, sentence, voice))

def start_audio_pipeline():
    """Start TTS and playback threads."""
    generator_thread = threading.Thread(target=tts_generator_worker, daemon=True)
    generator_thread.start()
    
    playback_thread = threading.Thread(target=audio_playback_worker, daemon=True)
    playback_thread.start()
    
    print("[AUDIO] Pipeline started")