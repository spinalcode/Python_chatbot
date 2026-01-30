#!/usr/bin/env python3
"""
Quick comparison of prompt sizes
"""

# Original prompt
from config_enhanced import SYSTEM_PROMPT as ORIGINAL

# Optimized prompt
from config_optimized import SYSTEM_PROMPT as OPTIMIZED

print("="*70)
print("SYSTEM PROMPT COMPARISON")
print("="*70)

orig_chars = len(ORIGINAL)
orig_tokens = orig_chars // 4

opt_chars = len(OPTIMIZED)
opt_tokens = opt_chars // 4

print(f"\nORIGINAL:")
print(f"  Characters: {orig_chars:,}")
print(f"  Est. Tokens: {orig_tokens:,}")

print(f"\nOPTIMIZED:")
print(f"  Characters: {opt_chars:,}")
print(f"  Est. Tokens: {opt_tokens:,}")

print(f"\nREDUCTION:")
reduction = ((orig_chars - opt_chars) / orig_chars) * 100
speedup = orig_tokens / opt_tokens
print(f"  Size: {reduction:.1f}% smaller")
print(f"  Speedup: {speedup:.1f}x faster context processing")

print(f"\n{'='*70}")
print("EXPECTED PERFORMANCE IMPROVEMENT")
print(f"{'='*70}")

print(f"\nCurrent (with big prompt):")
print(f"  LLM Latency: 9-10 seconds")
print(f"  Total Time:  20-27 seconds")

print(f"\nWith optimized prompt:")
print(f"  LLM Latency: 2-3 seconds  (4-5x faster!)")
print(f"  Total Time:  12-16 seconds (40% faster overall)")

print(f"\n{'='*70}")
print("TO TEST THE OPTIMIZED VERSION")
print(f"{'='*70}")
print("""
1. Backup current config:
   copy config_enhanced.py config_enhanced.backup

2. Replace with optimized:
   copy config_optimized.py config_enhanced.py

3. Run timing debug:
   python main_timing_debug.py

4. Compare results!
""")
