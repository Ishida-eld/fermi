import json
import os

def check_paths():
    print("Checking config.json paths...")
    with open("config.json", "r") as f:
        config = json.load(f)
        
    chars = config.get("characters", [])
    for c in chars:
        path = c.get("image_path")
        if path:
            exists = os.path.exists(path)
            print(f"Char {c.get('internal_id')}: {path} -> Exists? {exists}")
            
    presets = config.get("presets", [])
    for p in presets:
        path = p.get("character_data", {}).get("image_path")
        if path:
            exists = os.path.exists(path)
            print(f"Preset {p.get('name')} ({p.get('id')}): {path} -> Exists? {exists}")

if __name__ == "__main__":
    check_paths()
