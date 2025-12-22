import os
import sys
import json
from script_engine import ScriptEngine
from segmenter import Segmenter
from video_assembler import build_video

def main():
    print("=== Fermi Auto Video Generator ===")
    
    # 1. Input Interface
    if len(sys.argv) > 1:
        source_text = sys.argv[1]
    else:
        print("Enter the Topic or URL to generate a video for:")
        source_text = input("> ").strip()
        
    if not source_text:
        print("Error: No input provided.")
        return

    # 2. Script Generation
    if "--skip-gen" in sys.argv and os.path.exists("script.json"):
        print("\n[Phase 1] Skipping Generation. Loading existing script.json...")
        with open("script.json", "r", encoding="utf-8") as f:
            script = json.load(f)
    else:
        print(f"\n[Phase 1] Generating Script for: {source_text[:30]}...")
        try:
            engine = ScriptEngine()
            script = engine.generate_script(source_text)
            
            if not script:
                print("Error: Script generation failed.")
                return
                
            print("Script generated successfully!")
            print(f"Title: {script.get('title', 'Untitled')}")
            
            # Save script for reference
            with open("script.json", "w", encoding="utf-8") as f:
                json.dump(script, f, indent=2, ensure_ascii=False)
            
        except Exception as e:
            print(f"Critical Error in Script Engine: {e}")
            return

    # 3. Segmentation (Script → Visual Instructions)
    print("\n[Phase 2] Converting Script to Visual Segments...")
    try:
        segmenter = Segmenter()
        segments = segmenter.generate_segments(script)
        
        print(f"Generated {len(segments)} segments")
        
        # Save segments for reference and debugging
        with open("segments.json", "w", encoding="utf-8") as f:
            json.dump(segments, f, indent=2, ensure_ascii=False)
        
    except Exception as e:
        print(f"Critical Error in Segmenter: {e}")
        return

    # 3.5. Image Generation (NEW)
    print("\n[Phase 2.5] Generating Scene Images...")
    try:
        from agent_image_adapter import AgentImageAdapter
        
        image_adapter = AgentImageAdapter()
        generated_count = 0
        
        for segment in segments:
            visual = segment.get("visual", {})
            layout = visual.get("layout")
            
            if layout == "INTEGRATED_SCENE":
                # シーン画像を生成
                scene_desc = visual.get("scene_description", "")
                characters = visual.get("characters", [])
                style = visual.get("style", "")
                
                output_filename = f"scene_{segment['segment_id']}.png"
                
                image_path = image_adapter.generate_scene_with_characters(
                    scene_description=scene_desc,
                    characters=characters,
                    style_override=style,
                    output_filename=output_filename
                )
                
                # 生成画像パスをセグメントに追加
                segment["visual"]["generated_image_path"] = image_path
                generated_count += 1
        
        print(f"Generated {generated_count} scene images")
        
        # 更新されたセグメントを保存
        with open("segments.json", "w", encoding="utf-8") as f:
            json.dump(segments, f, indent=2, ensure_ascii=False)
        
    except Exception as e:
        print(f"Critical Error in Image Generation: {e}")
        return

    # 4. Video Assembly
    print("\n[Phase 3] Assembling Video (Audio + Visuals)...")
    output_filename = "output_full.mp4"
    
    try:
        # Updated: pass segments instead of script
        build_video(segments, output_filename=output_filename)
        print(f"\n[Success] Video generated: {output_filename}")
        print(f"Path: {os.path.abspath(output_filename)}")
        print(f"\nGenerated files:")
        print(f"  - script.json (台本)")
        print(f"  - segments.json (映像指示)")
        print(f"  - {output_filename} (最終動画)")
        
    except Exception as e:
        print(f"Critical Error in Video Assembly: {e}")

if __name__ == "__main__":
    main()
