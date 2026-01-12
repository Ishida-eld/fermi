import os
import json
from video_assembler import build_video

def debug_assemble():
    job_dir = os.path.abspath("jobs_data/test_bubble")
    segments_path = os.path.join(job_dir, "segments.json")
    output_path = os.path.join(job_dir, "debug_output.mp4")
    temp_dir = os.path.join(job_dir, "temp_assets")
    
    print(f"Loading segments from {segments_path}")
    with open(segments_path, "r") as f:
        data = json.load(f)
        if isinstance(data, list):
            segments = data
        else:
            segments = data.get("segments", [])
        
    print(segments)
        
    print(f"Building video to {output_path}")
    build_video(segments, output_filename=output_path, temp_dir=temp_dir)
    
    if os.path.exists(output_path):
        print("SUCCESS: Video created!")
    else:
        print("FAILURE: Video file not found.")

if __name__ == "__main__":
    debug_assemble()
