import json
import os
from tts_adapter import TTSAdapter
from visual_engine import VisualEngine
from moviepy import *

# --- Config ---
TEMP_DIR = "temp_assets"

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def _map_speaker_to_internal_id(speaker_name):
    """
    Map custom speaker name to internal ID (cameron/takeru).
    Reads from config.json to get the mapping.
    """
    try:
        if os.path.exists("config.json"):
            with open("config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
                for char in config.get("characters", []):
                    custom_name = char.get("name")
                    internal_id = char.get("internal_id")
                    if custom_name == speaker_name:
                        print(f"[VideoAssembler] Mapped speaker '{speaker_name}' -> internal_id='{internal_id}'")
                        return internal_id
    except Exception as e:
        print(f"Warning: Failed to map speaker name: {e}")
    
    # Fallback: return as-is (might be internal_id already, or "Display")
    return speaker_name

def build_video(segments, output_filename="output_full.mp4", temp_dir="temp_assets", bgm_volume=15, speaker_configs=None):
    """
    セグメントリストから動画を生成（新方式）
    
    Args:
        segments: セグメントのリスト（segments.jsonの内容）
        output_filename: 出力ファイル名
        temp_dir: 一時ファイルを保存するディレクトリ
    """
    ensure_dir(temp_dir)
    
    # Initialize TTS Adapter (supports both VOICEVOX and Google TTS)
    tts_adapter = TTSAdapter()
    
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
                img_path = _create_placeholder(i, text, temp_dir)
            
            # [Restored] Use AI-generated image directly (contains bubbles)
            # No hard overlay needed
            pass
        elif layout == "FULL_TEXT_BLACK":
            # 黒背景+テキスト
            img_path = _create_text_overlay(i, visual_data.get("text_overlay", ""), temp_dir)
        else:
            # その他のレイアウト（旧形式）
            visual_engine = VisualEngine()
            img_filename = os.path.join(temp_dir, f"frame_{i}.png")
            composite_img = visual_engine.generate_composite_from_segment(segment)
            composite_img.save(img_filename)
            img_path = img_filename
        
        # 2. Generate Audio
        # Map custom speaker name to internal ID (cameron/takeru) - Legacy
        speaker_internal_id = _map_speaker_to_internal_id(speaker)
        
        # [NEW Logic] Direct Voice ID extraction from Segment
        # Check if voice_id is embedded in the characters list for this speaker
        voice_id_override = None
        
        if layout == "INTEGRATED_SCENE":
             chars = visual_data.get("characters", [])
             # Find character matching the speaker
             target_char = next((c for c in chars if c.get("name") == speaker), None)
             if target_char and "voice_id" in target_char:
                 voice_id_override = target_char["voice_id"]
                 # Also update internal ID if voice_id suggests a known character? No, just use override.
        
        # Fallback for Manual Mode single character array if name matches
        if not voice_id_override and isinstance(visual_data.get("characters"), list):
             for c in visual_data["characters"]:
                 if c.get("name") == speaker and "voice_id" in c:
                     voice_id_override = c["voice_id"]
                     break

        audio_filename = os.path.join(temp_dir, f"audio_{i}.wav")
        
        # Call TTS with override if available
        tts_adapter.generate_audio(text, audio_filename, speaker_internal_id, speaker_id=voice_id_override)
        
        # 3. Create MoviePy Clips
        audio_clip = AudioFileClip(audio_filename)
        duration = audio_clip.duration + 0.5
        
        # Base video clip (Image)
        base_clip = ImageClip(img_path).with_duration(duration)
        
        if speaker != "Display" and speaker != "Narrator":
            # キャラクターの位置情報を取得
            char_pos = "center" # デフォルト
            if layout == "INTEGRATED_SCENE":
                 # integrated_segment_data (visual_data) から探す
                 chars = visual_data.get("characters", [])
                 for char in chars:
                     # 名前が一致するか部分一致するか
                     if char.get("name", "").lower() in speaker.lower() or speaker.lower() in char.get("name", "").lower():
                         char_pos = char.get("position", "center")
                         break
            
            # 吹き出し合成 (Deprecated in Assembler: Now handled in AgentImageAdapter during generation)
            # img_path = _add_speech_bubble(img_path, text, speaker, temp_dir, position=char_pos)
            base_clip = ImageClip(img_path).with_duration(duration)
            video_clip = base_clip
        else:
             video_clip = base_clip
        
        
        video_clip = video_clip.with_audio(audio_clip)
        clips.append(video_clip)
    
    print("Concatenating clips...")
    final_clip = concatenate_videoclips(clips, method="compose")
    
    # --- BGM Mixing ---
    # Check for both MP3 and WAV
    bgm_path = None
    for ext in ['.mp3', '.wav']:
        potential_path = f"assets/bgm/default{ext}"
        if os.path.exists(potential_path):
            bgm_path = potential_path
            break
    
    if bgm_path:
        print(f"Adding BGM from {bgm_path}...")
        try:
            # Load BGM
            bgm_clip = AudioFileClip(bgm_path)
            
            # Loop BGM to match video duration
            video_duration = final_clip.duration
            bgm_duration = bgm_clip.duration
            
            if video_duration > bgm_duration:
                # Calculate how many loops we need
                num_loops = int(video_duration / bgm_duration) + 1
                # Concatenate BGM clips
                bgm_clips = [bgm_clip] * num_loops
                bgm_loop = concatenate_audioclips(bgm_clips)
                # Trim to exact duration
                bgm_loop = bgm_loop.subclipped(0, video_duration)
            else:
                bgm_loop = bgm_clip.subclipped(0, video_duration)
            
            # Apply volume (convert percentage to factor)
            volume_factor = bgm_volume / 100.0
            bgm_loop = bgm_loop.with_volume_scaled(volume_factor)
            
            # Mix with original audio
            final_audio = CompositeAudioClip([final_clip.audio, bgm_loop])
            final_clip = final_clip.with_audio(final_audio)
        except Exception as e:
            print(f"Failed to add BGM: {e}")
    # ------------------
    
    print(f"Writing file to {output_filename}...")
    # Speed Optimization: preset='ultrafast', threads=4
    final_clip.write_videofile(
        output_filename, 
        fps=24, 
        codec='libx264', 
        audio_codec='aac',
        preset='ultrafast',
        threads=4
    )
    print("Done!")


def _add_speech_bubble(img_path, text, speaker_name, temp_dir, position="center"):
    """
    画像に吹き出しとテキストを合成する
    Python側での合成 (MediaOverlay logic)
    """
    from media_overlay import MediaOverlay
    
    # Initialize Overlay
    overlay_engine = MediaOverlay()
    
    # スマート配置情報の確認
    layout_path = os.path.splitext(img_path)[0] + ".layout.json"
    smart_layout = None
    if os.path.exists(layout_path):
        try:
            import json
            with open(layout_path, 'r') as f:
                smart_layout = json.load(f)
        except Exception as e:
            print(f"Failed to load smart layout: {e}")
            
    # Position logic (from smart layout or argument)
    # MediaOverlay handles basic positioning, but we might want to pass 'center', 'left', 'right'
    # The existing _add_speech_bubble logic in video_assembler.py was quite complex with tail drawing etc.
    # It might be better to delegate to MediaOverlay class if it supports it well, 
    # OR un-comment the existing code if it was robust.
    # Looking at media_overlay.py, it seems decent.
    # Let's use MediaOverlay class for simplicity and consistency.
    
    # 衝突回避などのPositioning補正
    # MediaOverlay.add_speech_bubble accepts 'position'
    
    target_pos = position
    if smart_layout and "position" in smart_layout:
         # If needed, override 
         pass
         
    # Generate output path
    base_name = os.path.basename(img_path)
    name_without_ext = os.path.splitext(base_name)[0]
    new_filename = f"bubbled_{name_without_ext}.png"
    new_path = os.path.join(temp_dir, new_filename)
    
    success = overlay_engine.add_speech_bubble(
        img_path, 
        text, 
        position=position, 
        output_path=new_path
    )
    
    if success:
        return new_path
    else:
        return img_path


    # Old logic removed for clarity


def _create_placeholder(index, text, temp_dir):
    """プレースホルダー画像を作成"""
    from PIL import Image, ImageDraw, ImageFont
    
    img_filename = os.path.join(temp_dir, f"placeholder_{index}.png")
    img = Image.new('RGB', (1920, 1080), color='#E8F4F8')
    draw = ImageDraw.Draw(img)
    
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 40)
    except:
        font = ImageFont.load_default()
    
    draw.text((100, 500), f"Placeholder: {text[:50]}", fill='#333333', font=font)
    img.save(img_filename)
    
    return img_filename

def _create_text_overlay(index, text, temp_dir):
    """黒背景+テキストオーバーレイ画像を作成"""
    from PIL import Image, ImageDraw, ImageFont
    
    img_filename = os.path.join(temp_dir, f"text_{index}.png")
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

def _create_subtitle_image(index, text, temp_dir):
    """字幕用の透過画像を作成（下部中央、スマート改行対応）"""
    from PIL import Image, ImageDraw, ImageFont
    import re
    
    img_filename = os.path.join(temp_dir, f"subtitle_{index}.png")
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
    
    # スマート改行: 文単位で分割
    def smart_wrap(text, max_chars_per_line=20):
        """
        文単位でテキストを改行する。
        句点（。）で分割し、各行が max_chars_per_line 以下になるように調整。
        """
        # 句点で分割
        sentences = re.split(r'([。！？])', text)
        
        # 句点を元の文に戻す
        merged_sentences = []
        for i in range(0, len(sentences), 2):
            if i + 1 < len(sentences):
                merged_sentences.append(sentences[i] + sentences[i+1])
            elif sentences[i]:  # 最後の文に句点がない場合
                merged_sentences.append(sentences[i])
        
        # 行に振り分け
        lines = []
        current_line = ""
        
        for sentence in merged_sentences:
            # 現在の行に追加できるか確認
            if len(current_line) + len(sentence) <= max_chars_per_line:
                current_line += sentence
            else:
                # 現在の行を確定し、新しい行を開始
                if current_line:
                    lines.append(current_line)
                current_line = sentence
        
        # 最後の行を追加
        if current_line:
            lines.append(current_line)
        
        # 行がない場合は元のテキストをそのまま使用
        if not lines:
            lines = [text]
        
        return lines
    
    # テキストを改行
    lines = smart_wrap(text, max_chars_per_line=20)
    
    # 各行を描画
    line_height = 60  # 行間
    total_height = len(lines) * line_height
    
    # 開始Y座標（下部中央）
    start_y = 1080 - 120 - total_height
    
    for i, line in enumerate(lines):
        # 各行の位置を計算
        bbox = draw.textbbox((0, 0), line, font=font)
        text_width = bbox[2] - bbox[0]
        
        x = (1920 - text_width) // 2  # 中央揃え
        y = start_y + i * line_height
        
        # Draw stroke
        for off_x in range(-stroke_width, stroke_width + 1):
            for off_y in range(-stroke_width, stroke_width + 1):
                draw.text((x + off_x, y + off_y), line, fill=stroke_color, font=font)
        
        # Draw main text
        draw.text((x, y), line, fill=text_color, font=font)
    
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
