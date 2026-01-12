import json
import os

def repair_config():
    print("Repairing config.json...")
    with open("config.json", "r") as f:
        config = json.load(f)
        
    dirty = False
    
    # 1. Repair Characters
    chars = config.get("characters", [])
    for c in chars:
        path = c.get("image_path")
        if path:
            if not os.path.exists(path):
                print(f"Broken char image for {c.get('internal_id')}: {path}")
                # Fallback check: does custom.png exist?
                custom_backup = f"assets/chars/{c.get('internal_id')}/custom.png"
                if os.path.exists(custom_backup):
                    print(f" -> Falling back to {custom_backup}")
                    c["image_path"] = custom_backup
                else:
                     print(" -> Removing image_path (fallback to default)")
                     del c["image_path"]
                dirty = True
            
    # 2. Repair Presets
    presets = config.get("presets", [])
    for p in presets:
        char_data = p.get("character_data", {})
        path = char_data.get("image_path")
        if path:
             if not os.path.exists(path):
                 print(f"Broken preset image for {p.get('name')}: {path}")
                 del char_data["image_path"]
                 dirty = True

    if dirty:
        print("Saving repaired config.json...")
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print("Done.")
    else:
        print("No repairs needed.")

if __name__ == "__main__":
    repair_config()
