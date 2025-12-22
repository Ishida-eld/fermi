import json
import os
from voicevox_adapter import VoicevoxAdapter
from visual_engine import VisualEngine
from moviepy import *

# --- Config ---
TEMP_DIR = "temp_assets"

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def build_video(segments, output_filename="output_full.mp4"):
    """
    セグメントリストから動画を生成（新方式）
    
    Args:
        segments: セグメントのリスト（segments.jsonの内容）
        output_filename: 出力ファイル名
    """
    ensure_dir(TEMP_DIR)
    
    # Initialize Engines
    vv_adapter = VoicevoxAdapter()
    
    clips = []
    
    print(f"Building video from {len(segments)} segments...")
    
    for i, segment in enumerate(segments):
        audio_data = segment.get("audio", {})
        visual_data = segment.get("visual", {})
        
        speaker = audio_data.get("speaker")
        text = audio_data.get("text")
        layout = visual_data.get("layout")
        
        print(f"Processing segment {i+1}: {speaker} - {text[:30]}...")
        
        # 1. Get Visual
        if layout == "INTEGRATED_SCENE":
            # 生成済み画像を使用
            img_path = visual_data.get("generated_image_path")
            if not img_path or not os.path.exists(img_path):
                print(f"  Warning: Generated image not found: {img_path}")
                # フォールバック: プレースホルダー
                img_path = _create_placeholder(i, text)
        elif layout == "FULL_TEXT_BLACK":
            # 黒背景+テキスト
            img_path = _create_text_overlay(i, visual_data.get("text_overlay", ""))
        else:
            # その他のレイアウト（旧形式）
            visual_engine = VisualEngine()
            img_filename = os.path.join(TEMP_DIR, f"frame_{i}.png")
            composite_img = visual_engine.generate_composite_from_segment(segment)
            composite_img.save(img_filename)
            img_path = img_filename
        
        # 2. Generate Audio
        audio_filename = os.path.join(TEMP_DIR, f"audio_{i}.wav")
        vv_adapter.generate_audio(text, audio_filename, speaker)
        
        # 3. Create MoviePy Clips
        audio_clip = AudioFileClip(audio_filename)
        duration = audio_clip.duration + 0.5
        
        # Base video clip (Image)
        base_clip = ImageClip(img_path).with_duration(duration)
        
        # Subtitle Clip (Text Overlay)
        # Display(ナレーション/タイトル)の場合は字幕を出さない（重複するため）
        if speaker != "Display":
            subtitle_img_path = _create_subtitle_image(i, text)
            subtitle_clip = ImageClip(subtitle_img_path).with_duration(duration)
            # Composite
            video_clip = CompositeVideoClip([base_clip, subtitle_clip])
        else:
             video_clip = base_clip
        
        video_clip = video_clip.with_audio(audio_clip)
        
        clips.append(video_clip)
    
    print("Concatenating clips...")
    final_clip = concatenate_videoclips(clips, method="compose")
    
    print(f"Writing file to {output_filename}...")
    final_clip.write_videofile(output_filename, fps=24, codec='libx264', audio_codec='aac')
    print("Done!")

def _create_placeholder(index, text):
    """プレースホルダー画像を作成"""
    from PIL import Image, ImageDraw, ImageFont
    
    img_filename = os.path.join(TEMP_DIR, f"placeholder_{index}.png")
    img = Image.new('RGB', (1920, 1080), color='#E8F4F8')
    draw = ImageDraw.Draw(img)
    
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 40)
    except:
        font = ImageFont.load_default()
    
    draw.text((100, 500), f"Placeholder: {text[:50]}", fill='#333333', font=font)
    img.save(img_filename)
    
    return img_filename

def _create_text_overlay(index, text):
    """黒背景+テキストオーバーレイ画像を作成"""
    from PIL import Image, ImageDraw, ImageFont
    
    img_filename = os.path.join(TEMP_DIR, f"text_{index}.png")
    img = Image.new('RGB', (1920, 1080), color='black')
    draw = ImageDraw.Draw(img)
    
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 80)
    except:
        font = ImageFont.load_default()
    
    # テキストを中央に配置
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    x = (1920 - text_width) // 2
    y = (1080 - text_height) // 2
    
    draw.text((x, y), text, fill='white', font=font)
    img.save(img_filename)
    
    return img_filename

    
    return img_filename

def _create_subtitle_image(index, text):
    """字幕用の透過画像を作成（下部中央）"""
    from PIL import Image, ImageDraw, ImageFont
    
    img_filename = os.path.join(TEMP_DIR, f"subtitle_{index}.png")
    # FullHD size, transparent
    img = Image.new('RGBA', (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    try:
        # Mac standard font
        font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 50)
    except:
        font = ImageFont.load_default()
    
    # Text styling
    text_color = "white"
    stroke_color = "black"
    stroke_width = 3
    
    # Calculate position (Bottom center)
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    
    x = (1920 - text_width) // 2
    y = 1080 - 120 - text_height  # 120px from bottom
    
    # Draw stroke
    x_offset, y_offset = x, y
    for off_x in range(-stroke_width, stroke_width + 1):
        for off_y in range(-stroke_width, stroke_width + 1):
            draw.text((x_offset + off_x, y_offset + off_y), text, fill=stroke_color, font=font)
            
    draw.text((x, y), text, fill=text_color, font=font)
    
    img.save(img_filename)
    return img_filename

def build_video_from_segments(segments_path="segments.json", output_filename="output.mp4"):
    """
    segments.jsonから動画を生成（後方互換性）
    """
    with open(segments_path, "r", encoding="utf-8") as f:
        segments = json.load(f)
    
    build_video(segments, output_filename)

if __name__ == "__main__":
    # Test with segments.json
    if os.path.exists("segments.json"):
        build_video_from_segments("segments.json", "test_from_segments.mp4")
    else:
        print("segments.json not found. Please run main.py first.")
