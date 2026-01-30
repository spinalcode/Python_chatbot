"""
Enhanced sentence splitting for audio_pipeline.
Handles more punctuation marks and creates better pauses.
"""

import re

def split_sentences_enhanced(text: str):
    """
    Split text into sentences with better punctuation handling.
    
    Splits on: . ! ? , ; : — ...
    
    Returns list of (sentence, movement) tuples.
    """
    result = []
    current_sentence = ""
    
    # Split on major punctuation that requires a pause
    # Pattern: Match text followed by punctuation
    # Punctuation: . ! ? , ; : — ... and their combinations
    pattern = r'([^.!?,;:—]+[.!?,;:—]+)'
    
    parts = re.findall(pattern, text)
    remaining = re.sub(pattern, '', text)
    
    for part in parts:
        # Extract movement tags from this part
        movements = re.findall(r'\[LOOK:(\w+)\]', part)
        movement = movements[0] if movements else None
        
        # Remove movement tags
        clean_part = re.sub(r'\[LOOK:\w+\]', '', part).strip()
        
        if clean_part:
            result.append((clean_part, movement))
    
    # Handle any remaining text (no punctuation at end)
    if remaining.strip():
        movements = re.findall(r'\[LOOK:(\w+)\]', remaining)
        movement = movements[0] if movements else None
        clean_remaining = re.sub(r'\[LOOK:\w+\]', '', remaining).strip()
        
        if clean_remaining:
            result.append((clean_remaining, movement))
    
    return result

def split_sentences_with_movements_enhanced(text: str):
    """
    Enhanced version that splits on more punctuation and extracts voice tags.
    
    Splits on:
    - Period (.)
    - Exclamation (!)
    - Question (?)
    - Comma (,) - IMPORTANT for natural pauses
    - Semicolon (;)
    - Colon (:)
    - Em dash (—)
    - Ellipsis (...)
    
    Movement and voice tags apply to the immediately following sentence part.
    Voice tags persist across sentences until changed.
    
    Examples:
    "[LOOK:up] Hi, how are you?"
    → [("Hi,", "up", "max"), ("how are you?", None, "max")]
    
    "[VOICE:british] [LOOK:left] Well, I say!"
    → [("Well,", "left", "british"), ("I say!", None, "british")]
    """
    import audio_pipeline
    
    result = []
    
    # Split by movement and voice tags to process each tagged section separately
    # Pattern: [LOOK:tag] or [VOICE:tag] followed by text
    segments = re.split(r'(\[(?:LOOK|VOICE):\w+\])', text)
    
    current_movement = None
    current_voice = audio_pipeline.persistent_voice  # Use global persistent voice!
    
    for segment in segments:
        segment = segment.strip()
        if not segment:
            continue
        
        # Check if this segment is a movement tag
        movement_match = re.match(r'\[LOOK:(\w+)\]', segment)
        if movement_match:
            # This is a movement tag - save it for the next text segment
            current_movement = movement_match.group(1)
            continue
        
        # Check if this segment is a voice tag
        voice_match = re.match(r'\[VOICE:(\w+)\]', segment)
        if voice_match:
            # This is a voice tag - update current voice (persists!)
            current_voice = voice_match.group(1)
            audio_pipeline.persistent_voice = current_voice  # Update global state!
            print(f"[VOICE] Switched to '{current_voice}' (will persist)")
            continue
        
        # This is text - split it on punctuation
        # Split while keeping punctuation attached
        parts = re.split(r'([^.!?,;:—…]+[.!?,;:—…]+)', segment)
        
        first_part = True
        for part in parts:
            part = part.strip()
            if not part or not re.search(r'\w', part):
                continue
            
            # Apply movement only to the first part after a tag
            if first_part and current_movement:
                result.append((part, current_movement, current_voice))
                current_movement = None  # Clear it after using
                first_part = False
            else:
                result.append((part, None, current_voice))
                first_part = False
    
    return result if result else []

# Test function
if __name__ == "__main__":
    test_cases = [
        "[LOOK:up] Hi, how are you? [LOOK:nod] I'm fine!",
        "[LOOK:left] Well... I don't know; maybe tomorrow?",
        "[LOOK:tilt_left] First part, second part: third part — fourth part.",
        "No punctuation at all",
        "[LOOK:down] Just one sentence.",
    ]
    
    print("Testing Enhanced Sentence Splitting")
    print("=" * 70)
    
    for test in test_cases:
        print(f"\nInput: {test}")
        result = split_sentences_with_movements_enhanced(test)
        print(f"Splits into {len(result)} parts:")
        for i, (sentence, movement, voice) in enumerate(result, 1):
            mov_str = f" [LOOK:{movement}]" if movement else ""
            voice_str = f" [VOICE:{voice}]" if voice != "max" else ""
            print(f"  {i}. '{sentence}'{mov_str}{voice_str}")
    
    print("\n" + "=" * 70)
    print("Benefits:")
    print("- Splits on commas for natural pauses")
    print("- Handles semicolons and colons")
    print("- Preserves ellipsis (...) for dramatic pauses")
    print("- More natural speech rhythm")
