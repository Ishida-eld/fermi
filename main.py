import argparse
import os
import sys
import json
import re
from dotenv import load_dotenv
from script_engine import ScriptEngine
from segmenter import Segmenter
from video_assembler import build_video

# Config Persistence
CONFIG_FILE = "config.json"

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return None # Use defaults in adapters if None

def normalize_speaker_name(name):
    """
    Normalize speaker names to internal IDs (Cameron/Takeru) based on Config.
    """
    # 1. Default Hardcoded Mapping (Legacy support)
    mapping = {
        "先生": "Cameron",
        "生徒": "Takeru",
        "Display": "Display" # Keep Display as Display
    }
    
    # 2. Dynamic Mapping from Config (User defined names)
    # e.g. "なる" -> "Cameron", "くっきー" -> "Takeru"
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
                for char in config.get("characters", []):
                    custom_name = char.get("name") # e.g. "なる"
                    internal_id = char.get("internal_id") # e.g. "cameron"
                    
                    if custom_name and internal_id:
                        # Map custom name to Capitalized Internal ID
                        mapping[custom_name] = internal_id.capitalize()
    except Exception as e:
        print(f"Warning: Failed to load config for name mapping: {e}")
    
    # Return mapped name if exists, otherwise return original (fallback)
    return mapping.get(name, name)

def parse_manual_script(file_path):
    """
    Parse a manual script file (TXT or JSON) into the internal structure.
    TXT Format:
      Display, Title of Video
      Cameron, Hello everyone.
      Takeru, Hi there.
    
    Args:
        file_path: Path to script file
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    
    # Try JSON first
    try:
        data = json.loads(content)
        # If it's already in the structure {"chapters": ...} or list of segments
        if "chapters" in data:
            # Flatten chapters to segments if found, for compatibility
            all_segments = []
            for chapter in data["chapters"]:
                all_segments.extend(chapter.get("content", []))
            return {
                "title": data.get("title", "Manual Script"),
                "segments": all_segments
            }
        if "segments" in data:
            return data
        if isinstance(data, list):
            # Assume it's a list of segments
            return {
                "title": "Manual Script",
                "segments": data
            }
    except json.JSONDecodeError:
        pass
    
    # Parse TXT (CSV-like)
    segments = []
    lines = content.split('\n')
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # Normalize separators: Allow Comma, Japanese Comma, Colon, Tab
        line = line.replace("，", ",") # Full-width comma
        line = line.replace("、", ",") # Japanese Ideographic comma
        line = line.replace("：", ",") # Full-width colon
        line = line.replace(":", ",")  # Half-width colon
        
        if "," in line:
            parts = line.split(",", 1)
            speaker = parts[0].strip()
            text = parts[1].strip()
        else:
            # Fallback for lines without separator
            speaker = "Cameron" 
            text = line
        
        # Keep speaker name as-is (no normalization)
        # Segmenter will handle speaker configs directly
        
        segments.append({
            "speaker": speaker,
            "line": text,
            "emotion": "normal",
            "background": "simple_blue" 
        })
        
    return {
        "title": "Manual Video",
        "segments": segments # Correct key for Segmenter
    }

def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="Fermi Auto Video Generator")
    parser.add_argument("topic", nargs="?", help="Topic or URL for auto-generation")
    parser.add_argument("--script-file", help="Path to a manual script file (txt or json)")
    parser.add_argument("--skip-gen", action="store_true", help="Skip generation and use existing script.json")
    parser.add_argument("--target-chars", type=int, default=3000, help="Target character count for script generation")
    parser.add_argument("--bgm-volume", type=int, default=15, help="BGM volume percentage (1-100)")
    parser.add_argument("--job-dir", default=".", help="Directory for job output")
    parser.add_argument("--json-output", action="store_true", help="Output result as JSON to stdout")
    parser.add_argument("--stop-after-images", action="store_true", help="Stop after generating images (for review)")
    parser.add_argument("--assemble-only", action="store_true", help="Skip generation and just assemble video from segments.json")
    
    args = parser.parse_args()

    # Redirect stdout to stderr if json-output is enabled, to keep stdout clean for the result JSON
    original_stdout = sys.stdout
    if args.json_output:
        sys.stdout = sys.stderr

    print("=== Fermi Auto Video Generator ===")
    
    # Setup Job Directory
    job_dir = os.path.abspath(args.job_dir)
    print(f"Job Directory: {job_dir}")
    if not os.path.exists(job_dir):
        os.makedirs(job_dir)

    script_path = os.path.join(job_dir, "script.json")
    segments_path = os.path.join(job_dir, "segments.json")
    output_video_path = "output_full.mp4" # Relative for internal use, absolute below

    try:
        # 1. Input & Script Acquisition (Skipped if assemble-only)
        script = None
        
        if args.assemble_only:
             print("\n[Phase 1-2.5] Skipping all generation steps (Assemble Only Mode)...")
             if not os.path.exists(segments_path):
                 raise ValueError("segments.json not found for assembly.")
             with open(segments_path, "r", encoding="utf-8") as f:
                 segments = json.load(f)
                 
        elif args.script_file:
            print(f"\n[Phase 1] Loading Manual Script: {args.script_file}")
            script = parse_manual_script(args.script_file)
            if not script:
                raise ValueError("Failed to parse script file.")
            
            with open(script_path, "w", encoding="utf-8") as f:
                json.dump(script, f, indent=2, ensure_ascii=False)
                
        elif args.skip_gen and os.path.exists(script_path):
            print("\n[Phase 1] Skipping Generation. Loading existing script.json...")
            with open(script_path, "r", encoding="utf-8") as f:
                script = json.load(f)
                
        else:
            # Auto Generation
            if not args.topic:
                if args.json_output:
                    raise ValueError("Topic is required for auto mode")
                    
                print("Enter the Topic or URL to generate a video for:")
                source_text = input("> ").strip()
                if not source_text:
                    raise ValueError("No input provided.")
            else:
                source_text = args.topic
                
            print(f"\n[Phase 1] Generating Script for: {source_text[:30]}...")
            print(f"Target Length: {args.target_chars} chars")
            
            engine = ScriptEngine()
            script = engine.generate_script(source_text, target_chars=args.target_chars)
            
            if not script:
                 raise ValueError("Script generation failed.")
                
            print("Script generated successfully!")
            print(f"Title: {script.get('title', 'Untitled')}")
            
            with open(script_path, "w", encoding="utf-8") as f:
                json.dump(script, f, indent=2, ensure_ascii=False)

        # 2. Segmentation & 3. Image Generation (Skip if Assemble Only)
        if not args.assemble_only:
            print("\n[Phase 2] Converting Script to Visual Segments...")
            segmenter = Segmenter(job_dir=job_dir)
            segments = segmenter.generate_segments(script)
            
            print(f"Generated {len(segments)} segments")
            
            with open(segments_path, "w", encoding="utf-8") as f:
                json.dump(segments, f, indent=2, ensure_ascii=False)
            
            # 3. Image Generation
            print("\n[Phase 2.5] Generating Scene Images...")
            from agent_image_adapter import AgentImageAdapter
            
            # Initialize Adapter with job_dir
            image_adapter = AgentImageAdapter(output_dir=os.path.join(job_dir, "images"))
            generated_count = 0
            
            # Count total images to generate
            total_images = sum(1 for s in segments if s.get("visual", {}).get("layout") == "INTEGRATED_SCENE")
            
            for segment in segments:
                visual = segment.get("visual", {})
                layout = visual.get("layout")
                
                if layout == "INTEGRATED_SCENE":
                    scene_desc = visual.get("scene_description", "")
                    characters = visual.get("characters", [])
                    style = visual.get("style", "")
                    
                    output_filename = f"scene_{segment['segment_id']}.png"
                    
                    print(f"[Progress] Generating image {generated_count + 1}/{total_images}", flush=True)
                    
                    image_path = image_adapter.generate_scene_with_characters(
                        scene_description=scene_desc,
                        characters=characters,
                        style_override=style,
                        output_filename=output_filename
                    )
                    
                    segment["visual"]["generated_image_path"] = image_path
                    generated_count += 1
                    
                    # Update segments.json progressively for live review
                    with open(segments_path, "w", encoding="utf-8") as f:
                        json.dump(segments, f, indent=2, ensure_ascii=False)
            
            print(f"Generated {generated_count} scene images")
            
            with open(segments_path, "w", encoding="utf-8") as f:
                json.dump(segments, f, indent=2, ensure_ascii=False)
            
            if args.stop_after_images:
                print("\n[Stopped] Stopping after image generation as requested.")
                if args.json_output:
                    # Restore stdout
                    sys.stdout = original_stdout
                    result = {
                        "status": "waiting_review",
                        "script_file": os.path.abspath(script_path),
                        "segments_file": os.path.abspath(segments_path),
                        "job_dir": os.path.abspath(job_dir)
                    }
                    print(json.dumps(result))
                return 

        # 4. Video Assembly
        print("\n[Phase 3] Assembling Video (Audio + Visuals)...")
        final_output_path = os.path.join(job_dir, output_video_path)
        temp_dir = os.path.join(job_dir, "temp_assets")
        
        build_video(segments, output_filename=final_output_path, temp_dir=temp_dir, bgm_volume=args.bgm_volume)
        
        print(f"\n[Success] Video generated: {final_output_path}")
        
        if args.json_output:
            # Restore stdout to print result
            sys.stdout = original_stdout
            # Extract generated images
            generated_images = []
            for seg in segments:
                if "visual" in seg and "generated_image_path" in seg["visual"]:
                    generated_images.append(os.path.abspath(seg["visual"]["generated_image_path"]))

            result = {
                "status": "success",
                "output_file": os.path.abspath(final_output_path),
                "script_file": os.path.abspath(script_path),
                "segments_file": os.path.abspath(segments_path),
                "images": generated_images
            }
            print(json.dumps(result))

    except Exception as e:
        print(f"Critical Error: {e}")
        if args.json_output:
            sys.stdout = original_stdout
            error_result = {
                "status": "error",
                "error": str(e)
            }
            print(json.dumps(error_result))
        sys.exit(1)

if __name__ == "__main__":
    main()
