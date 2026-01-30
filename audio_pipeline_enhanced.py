"""
Enhanced audio_pipeline with pronunciation fixes and subtitle updates.
This patches the original audio_pipeline to add:
1. Pronunciation corrections before TTS
2. Proper subtitle updates when sentences are spoken
3. Better sentence splitting (handles commas, semicolons, etc.)
"""

import audio_pipeline
from pronunciation_fixes import apply_pronunciation_fixes
from sentence_splitter_enhanced import split_sentences_with_movements_enhanced

# Store the original synthesize function
_original_synthesize = audio_pipeline.TextToSpeech.synthesize

# Patch the sentence splitting function
audio_pipeline.split_sentences_with_movements = split_sentences_with_movements_enhanced
print("[ENHANCEMENT] Using enhanced sentence splitter (splits on , ; : — etc.)")

def enhanced_synthesize(self, text: str, voice_override: str = None):
    """
    Enhanced synthesize that applies pronunciation fixes and supports voice override.
    """
    # Apply pronunciation corrections BEFORE synthesis
    corrected_text = apply_pronunciation_fixes(text)
    
    # Log if any changes were made
    if corrected_text != text:
        print(f"[PRONUNCIATION] Fixed: '{text[:50]}...' → '{corrected_text[:50]}...'")
    
    # Call original synthesize with corrected text and voice override
    return _original_synthesize(self, corrected_text, voice_override=voice_override)

# Patch the TextToSpeech class
audio_pipeline.TextToSpeech.synthesize = enhanced_synthesize

# Store original audio_callback setup
_original_playback_worker = audio_pipeline.audio_playback_worker

def enhanced_playback_worker():
    """
    Enhanced playback worker that updates subtitles properly.
    Subtitles stay visible for the entire duration of sentence playback.
    """
    from head_controller import set_head_movement
    import numpy as np
    import sounddevice as sd
    import time
    
    while True:
        item = audio_pipeline.AUDIO_QUEUE.get()
        if item is None:
            break
        
        samples, sample_rate, sentence_index, movement, sentence_text = item
        
        # Update current sentence display (for subtitles!)
        # Use the sentence_text directly from the queue (not index lookup)
        audio_pipeline.current_text_display = sentence_text
        print(f"[SUBTITLE] 📺 Displaying: '{sentence_text}'")
        
        # Handle movement
        if movement:
            print(f"[AUDIO] 🎭 Movement: {movement} (sentence #{sentence_index})")
            set_head_movement(movement, duration=2.5, sentence_index=sentence_index)
        
        audio_pipeline.current_sentence_index = sentence_index
        audio_pipeline.is_playing_event.set()
        
        # Audio playback with mouth amplitude
        samples_float = samples.astype(np.float32) / 32768.0
        samples_float *= audio_pipeline.VOICE_VOLUME
        samples_float = np.clip(samples_float, -1.0, 1.0)
        
        def audio_callback(outdata, frames, time_info, status):
            chunk_start = audio_callback.position
            chunk_end = min(chunk_start + frames, len(samples_float))
            chunk = samples_float[chunk_start:chunk_end]
            
            if len(chunk) > 0:
                amplitude = np.mean(np.abs(chunk)) * 32768
                
                if amplitude > audio_pipeline.mouth_amplitude:
                    audio_pipeline.mouth_amplitude = amplitude
                else:
                    audio_pipeline.mouth_amplitude = max(amplitude, audio_pipeline.mouth_amplitude * 0.85)
                
                if len(chunk) < frames:
                    outdata[:len(chunk), 0] = chunk
                    outdata[len(chunk):, 0] = 0
                else:
                    outdata[:, 0] = chunk
                
                audio_callback.position = chunk_end
            else:
                outdata.fill(0)
                audio_pipeline.mouth_amplitude = max(0, audio_pipeline.mouth_amplitude * 0.7)
        
        audio_callback.position = 0
        stream = sd.OutputStream(samplerate=sample_rate, channels=1, callback=audio_callback)
        
        with stream:
            sd.sleep(int(len(samples_float) / sample_rate * 1000))
        
        # IMPORTANT: Don't clear subtitle here!
        # Let it stay visible until the next sentence starts
        # Only clear when ALL sentences are done (in the outer loop)
        
        audio_pipeline.is_playing_event.clear()
        audio_pipeline.mouth_amplitude = 0
    
    # Clear subtitle only when completely done speaking
    audio_pipeline.current_text_display = ""
    audio_pipeline.current_sentences = []
    print("[SUBTITLE] 📺 Cleared - all sentences complete")

# Patch the playback worker
audio_pipeline.audio_playback_worker = enhanced_playback_worker

print("[ENHANCEMENT] Audio pipeline enhanced with:")
print("  ✓ Pronunciation fixes (AI → A I, FPS → F P S, etc.)")
print("  ✓ Subtitle updates (shows in 3D window)")
print("  ✓ Enhanced splitting (pauses on , ; : — etc.)")
