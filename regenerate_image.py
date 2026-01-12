import argparse
import json
import os
import sys
from dotenv import load_dotenv
from agent_image_adapter import AgentImageAdapter

def load_segments(job_dir):
    path = os.path.join(job_dir, "segments.json")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Segments file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_segments(job_dir, segments):
    path = os.path.join(job_dir, "segments.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(segments, f, indent=2, ensure_ascii=False)

def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="Regenerate a single image for a job")
    parser.add_argument("job_id", help="ID of the job")
    parser.add_argument("segment_index", type=int, help="Index of the segment to regenerate")
    parser.add_argument("--prompt-override", help="New prompt or scene description")
    parser.add_argument("--text-override", help="New dialogue text")
    parser.add_argument("--job-dir-base", default="jobs_data", help="Base directory for jobs")
    
    args = parser.parse_args()
    
    job_dir = os.path.join(args.job_dir_base, args.job_id)
    if not os.path.exists(job_dir):
        print(f"Error: Job not found at {job_dir}")
        sys.exit(1)
        
    try:
        segments = load_segments(job_dir)
        
        if args.segment_index < 0 or args.segment_index >= len(segments):
            print(f"Error: Invalid segment index {args.segment_index}")
            sys.exit(1)
            
        segment = segments[args.segment_index]
        visual = segment.get("visual", {})
        
        # Update text/prompt if provided
        if args.text_override:
            # Update the first character's dialogue if characters exist
            if "characters" in visual and visual["characters"]:
                 # Just update the first speaking character for simplicity or the instruction
                 # Ideally we should find the speaker.
                 # For now, update the 'line' in root and dialogue in characters[0]
                 segment["line"] = args.text_override
                 for char in visual["characters"]:
                     if char.get("dialogue"):
                         char["dialogue"] = args.text_override
            
        if args.prompt_override:
            visual["scene_description"] = args.prompt_override
            
        # Re-initialize Adapter
        image_adapter = AgentImageAdapter(output_dir=os.path.join(job_dir, "images"))
        
        scene_desc = visual.get("scene_description", "")
        characters = visual.get("characters", [])
        style = visual.get("style", "")
        
        # Force fresh filename to avoid caching issues in frontend
        import time
        output_filename = f"scene_{segment['segment_id']}_{int(time.time())}.png"
        
        print(f"Regenerating image for Segment {args.segment_index}...")
        
        image_path = image_adapter.generate_scene_with_characters(
            scene_description=scene_desc,
            characters=characters,
            style_override=style,
            output_filename=output_filename
        )
        
        # Update segment with new image path
        visual["generated_image_path"] = image_path
        
        save_segments(job_dir, segments)
        
        print(json.dumps({
            "status": "success", 
            "image_path": image_path,
            "image_url": f"/jobs_data/{args.job_id}/images/{output_filename}"
        }))
        
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
