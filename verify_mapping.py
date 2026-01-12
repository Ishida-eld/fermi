
import json
import os
import sys

# Mock config.json
mock_config = {
    "characters": [
        {
            "internal_id": "cameron",
            "name": "進行"
        },
        {
            "internal_id": "takeru",
            "name": "解説"
        }
    ]
}

with open("config.json", "w", encoding="utf-8") as f:
    json.dump(mock_config, f, ensure_ascii=False)

# Import functions from main.py
# We need to suppress print output to keep it clean
try:
    from main import normalize_speaker_name, parse_manual_script
except ImportError:
    print("Could not import main.py")
    sys.exit(1)

print("--- Testing normalize_speaker_name ---")
# Reload config logic internal to main if needed?
# main.py reads config in normalize_speaker_name every time?
# Let's check main.py implementation:
# Yes, it opens config.json every time inside normalize_speaker_name (inefficient but good for test)

normalized_1 = normalize_speaker_name("進行")
normalized_2 = normalize_speaker_name("解説")
normalized_3 = normalize_speaker_name("Unknown")

print(f"'進行' -> '{normalized_1}' (Expected: Cameron)")
print(f"'解説' -> '{normalized_2}' (Expected: Takeru)")
print(f"'Unknown' -> '{normalized_3}' (Expected: Unknown)")

print("\n--- Testing parse_manual_script ---")
script_case = """
進行,こんにちは
解説,どうも
"""
dummy_script_path = "dummy_script.txt"
with open(dummy_script_path, "w", encoding="utf-8") as f:
    f.write(script_case)

result = parse_manual_script(dummy_script_path)
segments = result.get("segments", [])

for seg in segments:
    print(f"Speaker: {seg['speaker']} | Line: {seg['line']}")
