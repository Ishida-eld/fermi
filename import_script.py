import json
import sys

def convert_line_to_segment(line_text):
    # Remove whitespace
    line_text = line_text.strip()
    if not line_text:
        return None
        
    # Split by first comma
    parts = line_text.split(",", 1)
    if len(parts) < 2:
        return None
        
    raw_speaker = parts[0].strip()
    content = parts[1].strip()
    
    # Mapping
    if "櫻歌ミコ" in raw_speaker:
        speaker = "Cameron"
        emotion = "normal"
    elif "ずんだもん" in raw_speaker:
        speaker = "Takeru"
        emotion = "normal"
    else:
        # Fallback or other speakers
        speaker = "Display" if "Display" in raw_speaker else "Cameron"
        emotion = "none"
        
    return {
        "speaker": speaker,
        "line": content,
        "emotion": emotion,
        "background": "simple_blue" # Default background
    }

def main():
    print("Paste the script text below (Ctrl+D or Ctrl+Z on empty line to finish):")
    # Read from stdin until EOF
    input_lines = sys.stdin.readlines()
    
    segments = []
    
    # Add title segment (placeholder)
    segments.append({
        "speaker": "Display",
        "line": "【タイトル】Imported Script",
        "emotion": "none",
        "background": "black"
    })
    
    for line in input_lines:
        seg = convert_line_to_segment(line)
        if seg:
            segments.append(seg)
            
    # Add ending segment (placeholder)
    segments.append({
        "speaker": "Display",
        "line": "【終了】",
        "emotion": "none",
        "background": "black"
    })
            
    script = {
        "title": "Imported_Script",
        "segments": segments
    }
    
    with open("script.json", "w", encoding="utf-8") as f:
        json.dump(script, f, indent=2, ensure_ascii=False)
        
    print(f"\n✓ Converted {len(segments)} lines to script.json")

if __name__ == "__main__":
    main()
