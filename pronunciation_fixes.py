"""
Pronunciation correction system for TTS.
Fixes common mispronunciations by replacing problematic words before synthesis.
"""

import re

# ============================================================================
# PRONUNCIATION DICTIONARY
# ============================================================================
# Add entries here for words that get mispronounced
# Format: "word_written": "word_spoken"

PRONUNCIATION_FIXES = {
    # Acronyms - spell them out
    "AI": "A I",
    "FPS": "F P S",
    "3D": "3 Dee",
    "API": "A P I",
    "GPU": "G P U",
    "CPU": "C P U",
    "RAM": "R A M",
    "HTML": "H T M L",
    "CSS": "C S S",
    "TTS": "T T S",
    "UI": "U I",
    "UX": "U X",
    "VR": "V R",
    "AR": "A R",
    "ML": "M L",
    "NLP": "N L P",
    
    # Common tech terms
    "API's": "A P I's",
    "APIs": "A P I's",
    "GPUs": "G P U's",
    "LLM": "L L M",
    "LLMs": "L L M's",
    
    # Names that get mispronounced
    "Ollama": "Oh-lah-ma",
    "XTTS": "X T T S",
    "PyTorch": "Pie-Torch",
    "NumPy": "Num-Pie",
    
    # Numbers and measurements
    "2D": "2 Dee",
    "4K": "4 Kay",
    "8K": "8 Kay",
    "1080p": "ten-eighty pee",
    "4K60": "4 Kay sixty",
    
    # Common abbreviations
    "etc": "et cetera",
    "vs": "versus",
    "e.g.": "for example",
    "i.e.": "that is",
    
    # Add your own custom fixes here!
    # "word": "pronunciation",
}

def apply_pronunciation_fixes(text: str) -> str:
    """
    Apply pronunciation corrections to text before TTS.
    
    This function:
    1. Finds words from the pronunciation dictionary
    2. Replaces them with phonetic spellings
    3. Preserves case and punctuation where possible
    
    Args:
        text: Text to fix
        
    Returns:
        Text with pronunciation corrections applied
    """
    # Work on a copy
    result = text
    
    # Sort by length (longest first) to handle "APIs" before "API"
    sorted_words = sorted(PRONUNCIATION_FIXES.items(), key=lambda x: len(x[0]), reverse=True)
    
    for word, pronunciation in sorted_words:
        # Create case-insensitive pattern with word boundaries
        # This ensures we match whole words, not parts of words
        pattern = r'\b' + re.escape(word) + r'\b'
        
        # Replace with pronunciation, preserving surrounding text
        result = re.sub(pattern, pronunciation, result, flags=re.IGNORECASE)
    
    return result

def add_custom_pronunciation(word: str, pronunciation: str):
    """
    Add a custom pronunciation at runtime.
    
    Example:
        add_custom_pronunciation("NVIDIA", "En-vid-ee-ah")
    """
    PRONUNCIATION_FIXES[word] = pronunciation
    print(f"[PRONUNCIATION] Added: '{word}' → '{pronunciation}'")

def remove_pronunciation(word: str):
    """Remove a pronunciation fix."""
    if word in PRONUNCIATION_FIXES:
        del PRONUNCIATION_FIXES[word]
        print(f"[PRONUNCIATION] Removed: '{word}'")

def list_pronunciations():
    """List all current pronunciation fixes."""
    print("\n[PRONUNCIATION] Current fixes:")
    print("=" * 60)
    for word, pronunciation in sorted(PRONUNCIATION_FIXES.items()):
        print(f"  {word:20} → {pronunciation}")
    print("=" * 60)

# ============================================================================
# TESTING
# ============================================================================

if __name__ == "__main__":
    # Test the pronunciation fixes
    test_cases = [
        "I work with AI and ML models.",
        "The GPU handles 3D rendering at 60 FPS.",
        "We use APIs to connect different systems.",
        "This is a 4K display with HDR support.",
        "The TTS system converts text to speech.",
    ]
    
    print("\nPronunciation Fix Tests:")
    print("=" * 60)
    for test in test_cases:
        fixed = apply_pronunciation_fixes(test)
        print(f"\nOriginal: {test}")
        print(f"Fixed:    {fixed}")
    print("=" * 60)
