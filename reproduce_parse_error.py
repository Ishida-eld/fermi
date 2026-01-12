
import json

def normalize_speaker_name(name):
    # Mock
    return name

def parse_manual_script(content):
    segments = []
    lines = content.split('\n')
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # Current Logic in main.py
        line = line.replace("，", ",") # Full-width comma to half-width
        
        if "," in line:
            parts = line.split(",", 1)
            speaker = parts[0].strip()
            text = parts[1].strip()
        else:
            # Fallback
            speaker = "Cameron" 
            text = line
        
        speaker = normalize_speaker_name(speaker)
        
        segments.append({
            "speaker": speaker,
            "line": text,
        })
        
    return segments

# Test Case 1: Japanese Comma
input_1 = """
先生、こんにちは
生徒、こんにちは
"""

# Test Case 2: Colon
input_2 = """
先生：こんにちは
生徒：こんにちは
"""

# Test Case 3: Correct Comma
input_3 = """
先生,こんにちは
生徒,こんにちは
"""

print("--- Test 1 (Japanese Comma) ---")
print(json.dumps(parse_manual_script(input_1), indent=2, ensure_ascii=False))

print("\n--- Test 2 (Colon) ---")
print(json.dumps(parse_manual_script(input_2), indent=2, ensure_ascii=False))

print("\n--- Test 3 (Correct Comma) ---")
print(json.dumps(parse_manual_script(input_3), indent=2, ensure_ascii=False))
