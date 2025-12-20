import json
import time
import os
from pathlib import Path
from typing import List, Dict, Optional
from PIL import Image, ImageDraw, ImageFont
import google.generativeai as genai

class AgentImageAdapter:
    """
    画像生成を担当するアダプター。
    Gemini APIを使用して実際の画像を生成。
    """
    
    def __init__(self):
        self.output_dir = Path("generated_images")
        self.output_dir.mkdir(exist_ok=True)
        self.request_file = Path("image_generation_requests.json")
        
        # Gemini API設定
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable not set")
        genai.configure(api_key=api_key)
        
        # 画像生成モデル
        self.image_model = genai.GenerativeModel('gemini-3-pro-image-preview')
        
        # キャラクター参照画像のパス
        self.char_refs = {
            "cameron": Path("assets/chars/cameron/default.png"),
            "takeru": Path("assets/chars/takeru/default.png")
        }
        
        # 背景アセットのパス
        self.bg_refs = {
            "blackboard": Path("assets/bg/blackboard.png")
        }
        
        # スタイルガイド（参考動画スタイル）
        self.style_guide = (
            "chibi anime style, simplified character design, 2.5 head-to-body ratio, "
            "large expressive eyes, round face, deformed proportions, "
            "clean lines, soft pastel colors, educational manga aesthetic, "
            "flat 2D illustration, cute and approachable style"
        )
    
    def generate_scene_with_characters(
        self,
        scene_description: str,
        characters: List[Dict],
        style_override: Optional[str] = None,
        output_filename: Optional[str] = None
    ) -> str:
        """
        キャラクターを含むシーン全体を生成
        Gemini APIを使用して実際の画像を生成
        
        Args:
            scene_description: シーンの説明（背景・状況）
            characters: キャラクター情報のリスト
            style_override: スタイルガイドの上書き（オプション）
            output_filename: 出力ファイル名（オプション）
        
        Returns:
            生成された画像のパス
        """
        if not output_filename:
            timestamp = int(time.time())
            output_filename = f"scene_{timestamp}.png"
        
        output_path = self.output_dir / output_filename
        
        # 既に存在する場合はスキップ
        if output_path.exists():
            print(f"[AgentImageAdapter] File exists, using existing: {output_path}")
            return str(output_path)
            
        # プロンプト構築
        prompt = self._build_prompt(scene_description, characters, style_override)
        
        # 参照画像のパスを取得（キャラクター一貫性のため必須）
        reference_images = self._get_reference_images(characters, scene_description)
        
        # リクエストをログ
        self._log_request(prompt, reference_images, str(output_path), characters)
        
        # 実際の画像生成
        print(f"[AgentImageAdapter] Generating image with Gemini API...")
        print(f"  Prompt: {prompt[:100]}...")
        print(f"  References: {len(reference_images)} images")
        
        try:
            # Gemini APIで画像生成
            generated_image = self._generate_with_gemini(prompt, reference_images)
            
            if generated_image:
                # 画像を保存
                generated_image.save(output_path)
                print(f"  ✓ Image generated successfully: {output_path}")
                return str(output_path)
            else:
                print(f"  ⚠ Image generation failed, creating placeholder")
                self._generate_placeholder(prompt, output_path, characters)
                return str(output_path)
                
        except Exception as e:
            print(f"  ⚠ Image generation error: {e}")
            print(f"  Creating placeholder instead")
            self._generate_placeholder(prompt, output_path, characters)
            return str(output_path)
    
    def _build_prompt(
        self,
        scene_description: str,
        characters: List[Dict],
        style_override: Optional[str]
    ) -> str:
        """
        16:9最適化プロンプト生成
        横長画面を目一杯使った、ダイナミックな構図を実現
        """
        style = style_override or self.style_guide
        
        # 1. アスペクト比と構図の基本
        composition = "16:9 aspect ratio, wide horizontal composition"
        
        # カメラアングル（多様性を持たせる）
        camera_angle = self._get_camera_angle(scene_description, characters)
        composition += f", {camera_angle}"
        
        # 2. 詳細な背景（キャラクター情報を渡して説明的シーンを検出）
        background = self._get_detailed_background(scene_description, characters)
        
        # 3. 照明
        lighting = "natural light from window, soft shadows on characters and floor, ambient indoor lighting"
        
        # 4. キャラクター配置とポーズ
        if not characters:
            # キャラクターなし - イラストのみ
            char_section = "no characters, illustration only, object focus"
        elif len(characters) == 1:
            # 1キャラクター - 画面いっぱいに
            char = characters[0]
            pose = self._get_dynamic_pose(char.get("emotion", "normal"), char.get("dialogue", ""))
            char_section = (
                f"{char['name']} filling most of frame, "
                f"{pose}, "
                f"{char.get('emotion', 'normal')} expression, "
                f"full body or large bust shot"
            )
            if char.get("dialogue"):
                char_section += f", saying: \"{char['dialogue']}\""
        else:
            # 2キャラクター - 左右に大きく配置
            # 発言しているキャラクターを特定
            speaking_char = None
            for char in characters:
                if char.get("dialogue"):
                    speaking_char = char
                    break
            
            char_parts = []
            for i, char in enumerate(characters):
                side = "left" if i == 0 else "right"
                pose = self._get_dynamic_pose(char.get("emotion", "normal"), char.get("dialogue", ""))
                
                char_desc = (
                    f"{char['name']} on {side} side of frame, "
                    f"filling {side} half, "
                    f"{pose}, "
                    f"{char.get('emotion', 'normal')} expression"
                )
                # 発言しているキャラクターのみにセリフを付ける
                if char == speaking_char and char.get("dialogue"):
                    char_desc += (
                        f", CRITICAL: ONLY {char['name']} speaks, "
                        f"ONLY {char['name']} has speech bubble, "
                        f"speech bubble text: \"{char['dialogue']}\", "
                        f"DO NOT add speech bubbles to other characters, "
                        f"DO NOT create new dialogue"
                    )
                char_parts.append(char_desc)
            
            char_section = ", ".join(char_parts) + ", facing each other, dynamic conversation composition"
        
        # 5. 吹き出し配置
        bubble_section = "manga speech bubbles with Japanese text, distributed across frame width, natural layout"
        
        # 6. プロンプト組み立て
        prompt = f"{composition}, {background}, {lighting}, {char_section}, {bubble_section}, {style}"
        
        return prompt
    
    def _get_detailed_background(self, scene_description: str, characters: List[Dict] = None) -> str:
        """
        詳細な背景描写を返す
        説明的なセリフを検出し、背景に図解・イラストを追加
        """
        # セリフから説明的な内容を検出
        if characters:
            dialogues = [c.get("dialogue", "") for c in characters]
            combined_dialogue = " ".join(dialogues)
            
            # 太陽系・惑星の説明
            if any(word in combined_dialogue for word in ["太陽系", "惑星", "太陽", "地球"]):
                return (
                    "BACKGROUND: Large educational illustration filling entire background: "
                    "detailed solar system diagram with sun at center and planets orbiting, "
                    "planet names and orbit lines clearly visible, "
                    "distance labels and scale indicators, "
                    "colorful infographic style, "
                    "illustration covers whole background, characters in front of illustration"
                )
            
            # 銀河・宇宙の説明
            elif any(word in combined_dialogue for word in ["銀河", "宇宙", "光年"]):
                return (
                    "BACKGROUND: Large educational illustration filling entire background: "
                    "detailed galaxy spiral diagram with stars and cosmic elements, "
                    "distance scale visualization with light-year markers, "
                    "colorful space infographic, "
                    "illustration covers whole background, characters in front of illustration"
                )
            
            # 数値・データの説明
            elif any(word in combined_dialogue for word in ["約", "倍", "%", "数"]):
                return (
                    "BACKGROUND: Large educational chart filling entire background: "
                    "detailed bar chart or graph with clear data visualization, "
                    "numerical labels and axis markers visible, "
                    "colorful infographic style, "
                    "chart covers whole background, characters in front of chart"
                )
            
            # 化学式・分子の説明
            elif any(word in combined_dialogue for word in ["化学式", "分子", "CO", "H2O", "O2"]):
                return (
                    "BACKGROUND: Large educational illustration filling entire background: "
                    "detailed molecular structure diagram with atoms and bonds, "
                    "chemical formulas and element symbols clearly visible, "
                    "colorful chemistry infographic, "
                    "illustration covers whole background, characters in front of illustration"
                )
            
            # 生物・細胞の説明
            elif any(word in combined_dialogue for word in ["細胞", "葉緑体", "クロロフィル", "光合成"]):
                return (
                    "BACKGROUND: Large educational illustration filling entire background: "
                    "detailed plant cell or chloroplast diagram with labeled parts, "
                    "biological structures and processes clearly illustrated, "
                    "colorful biology infographic, "
                    "illustration covers whole background, characters in front of illustration"
                )
        
        # 黒板シーン
        if "blackboard" in scene_description.lower():
            return (
                "detailed classroom interior, "
                "green blackboard on back wall, "
                "wooden window frames on side, "
                "desks partially visible, "
                "educational setting with depth and perspective"
            )
        elif "indoor" in scene_description.lower() or "room" in scene_description.lower():
            return (
                "indoor room with large window, "
                "window frame and glass visible, "
                "natural light streaming in, "
                "wall texture, wooden floor, "
                "spacious feeling with depth"
            )
        else:
            # デフォルトはシンプル背景
            return scene_description
    
    def _get_dynamic_pose(self, emotion: str, dialogue: str) -> str:
        """
        感情とセリフから動的なポーズを決定
        """
        if not dialogue:
            return "standing naturally, slight gesture"
        
        # セリフの特徴から判定
        if "！" in dialogue or "!!" in dialogue:
            return "both arms spread wide, excited dynamic pose, energetic gesture"
        elif "？" in dialogue or "どう" in dialogue or "なぜ" in dialogue:
            return "hand on chin, thinking pose, questioning gesture"
        elif any(word in dialogue for word in ["だから", "つまり", "例えば", "実は"]):
            return "pointing finger upward, explaining gesture, arm extended confidently"
        elif emotion == "surprised":
            return "hands up near face, surprised gesture, eyes wide"
        else:
            return "one hand gesturing naturally, conversation pose, expressive body language"
    
    def _get_camera_angle(self, scene_description: str, characters: List[Dict] = None) -> str:
        """
        カメラアングルの多様化
        """
        if not characters:
            return "front view, eye level"
        
        # セリフから判定
        if characters:
            dialogues = " ".join([c.get("dialogue", "") for c in characters])
            
            # 驚きや興奮 → ローアングル
            if "！" in dialogues or "すごい" in dialogues or "ええっ" in dialogues:
                return "low angle, looking up at characters, dynamic perspective"
            
            # 説明的 → サイドビュー
            elif any(word in dialogues for word in ["つまり", "例えば", "だから"]):
                return "slight side angle, three-quarter view"
            
            # 質問 → クローズアップ
            elif "？" in dialogues and len(dialogues) < 50:
                return "medium close-up, face focus"
        
        # デフォルト
        return "front view, eye level"

    def _log_request(self, prompt, reference_images, output_path, characters=None):
        """
        画像生成リクエストをJSONファイルに記録
        """
        request_data = {
            "prompt": prompt,
            "reference_images": [str(p) for p in reference_images],
            "output_path": str(output_path),
            "status": "pending",
            "created_at": time.time(),
            "characters": characters or [] 
        }
        
        requests = []
        if self.request_file.exists():
            with open(self.request_file, "r", encoding="utf-8") as f:
                try:
                    requests = json.load(f)
                except json.JSONDecodeError:
                    requests = []
        
        # 同じパスのリクエストがあれば更新（今回は追加のみで単純化）
        requests.append(request_data)
        
        with open(self.request_file, "w", encoding="utf-8") as f:
            json.dump(requests, f, indent=2, ensure_ascii=False)
    
    def _get_reference_images(self, characters: List[Dict], scene_description: str = "") -> List[Path]:
        """
        キャラクターと背景の参照画像パスを取得
        キャラクターがいる場合は参照画像が必須
        """
        references = []
        seen = set()
        
        # キャラクター参照（最優先）
        for char in characters:
            name = char.get("name")
            if name and name in self.char_refs and name not in seen:
                ref_path = self.char_refs[name]
                if ref_path.exists():
                    references.append(ref_path)
                    seen.add(name)
                else:
                    print(f"  ⚠ Warning: Reference image not found for {name}: {ref_path}")
        
        # 背景参照（オプション）
        if "blackboard" in scene_description.lower() and "blackboard" in self.bg_refs:
            bg_path = self.bg_refs["blackboard"]
            if bg_path.exists():
                references.append(bg_path)
        
        # キャラクターがいるのに参照画像がない場合は警告
        if characters and not references:
            char_names = [c.get('name') for c in characters]
            print(f"  ⚠ ERROR: No reference images found for characters: {char_names}")
        
        return references
    
    def _generate_with_gemini(self, prompt: str, reference_images: List[Path]) -> Optional[Image.Image]:
        """
        Gemini APIを使用して画像を生成
        参照画像を最優先し、キャラクターの一貫性を確保
        
        Args:
            prompt: 画像生成プロンプト
            reference_images: 参照画像のパスリスト
            
        Returns:
            生成された画像（PIL Image）、失敗時はNone
        """
        try:
            # 参照画像を読み込み
            ref_image_objects = []
            for ref_path in reference_images:
                if ref_path.exists():
                    ref_img = Image.open(ref_path)
                    ref_image_objects.append(ref_img)
                    print(f"    Loaded reference: {ref_path.name}")
            
            # Gemini APIで画像生成
            if ref_image_objects:
                # 自然言語での指示（参照画像の使い方を明確に）
                natural_instruction = (
                    "Please reflect the characters shown in the reference images above into the generated image exactly as they appear. "
                    "Match all appearance details from the reference images: hair color, facial features, clothing, everything. "
                    "Only change the pose and expression."
                )
                
                # 構造化された指示
                structured_instruction = (
                    "CRITICAL RULES:\n"
                    "1. Character appearance: EXACTLY as shown in reference images\n"
                    "2. Hair color: DO NOT change\n"
                    "3. Clothing: DO NOT change\n"
                    "4. Face features: DO NOT change\n"
                    "5. Only change: pose and expression\n\n"
                    f"{prompt}"
                )
                
                # 参照画像を3回繰り返し、間に説明を挟む
                contents = [
                    *ref_image_objects,  # 1回目
                    "These are the character designs to copy exactly.",
                    *ref_image_objects,  # 2回目
                    natural_instruction,
                    *ref_image_objects,  # 3回目
                    structured_instruction
                ]
                
                print(f"    Generating with {len(ref_image_objects)} reference images (repeated 3x)")
                
                # temperatureを下げて一貫性を向上
                response = self.image_model.generate_content(
                    contents,
                    generation_config={
                        "temperature": 0.4,  # 低い = より一貫性が高い
                    }
                )
            else:
                # キャラクターなしのシーン
                print(f"    Generating without reference images")
                response = self.image_model.generate_content(prompt)
            
            # 生成された画像を取得
            if hasattr(response, 'images') and response.images:
                return response.images[0]._pil_image
            elif hasattr(response, '_result') and hasattr(response._result, 'candidates'):
                for candidate in response._result.candidates:
                    if hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                        for part in candidate.content.parts:
                            if hasattr(part, 'inline_data'):
                                import io
                                image_bytes = part.inline_data.data
                                return Image.open(io.BytesIO(image_bytes))
            
            print(f"    No image data found in response")
            return None
            
        except Exception as e:
            print(f"    Gemini API error: {e}")
            import traceback
            traceback.print_exc()
            return None
    

    
    def _generate_placeholder(self, prompt: str, output_path: Path, characters: List[Dict]):
        """
        プレースホルダー画像を生成（開発用）
        """
        # 1280x720のキャンバス
        img = Image.new("RGB", (1280, 720), color="#B8E6F5")
        draw = ImageDraw.Draw(img)
        
        try:
            font = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc", 24)
            title_font = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", 32)
        except:
            font = ImageFont.load_default()
            title_font = ImageFont.load_default()
        
        # タイトル
        draw.text((50, 30), "Placeholder Image", fill="black", font=title_font)
        
        # プロンプト（最初の200文字）
        y_offset = 100
        prompt_lines = [prompt[i:i+60] for i in range(0, min(len(prompt), 200), 60)]
        for line in prompt_lines:
            draw.text((50, y_offset), line, fill="black", font=font)
            y_offset += 35
        
        # キャラクター情報
        y_offset += 30
        draw.text((50, y_offset), "Characters:", fill="black", font=title_font)
        y_offset += 50
        
        for char in characters:
            name = char.get("name", "unknown")
            position = char.get("position", "center")
            emotion = char.get("emotion", "normal")
            dialogue = char.get("dialogue", "")
            
            char_text = f"- {name} ({position}, {emotion})"
            draw.text((50, y_offset), char_text, fill="black", font=font)
            y_offset += 35
            
            if dialogue:
                dialogue_text = f"  \"{dialogue[:40]}...\""
                draw.text((70, y_offset), dialogue_text, fill="#333333", font=font)
                y_offset += 35
        
        # 保存
        img.save(output_path)
        print(f"  Placeholder saved: {output_path}")
    
    # 後方互換性のため、旧メソッドも残す
    def generate_image(self, prompt, negative_prompt="", include_asset=None, output_filename=None):
        """
        旧形式の画像生成（後方互換性のため残す）
        """
        if not output_filename:
            output_filename = f"generated_{int(time.time())}_{hash(prompt) % 10000}.png"
        
        output_path = self.output_dir / output_filename
        
        # 簡易的なプレースホルダー生成
        img = Image.new("RGB", (1280, 720), color="#E8F7FC")
        draw = ImageDraw.Draw(img)
        
        try:
            font = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc", 20)
        except:
            font = ImageFont.load_default()
        
        draw.text((50, 50), f"Prompt: {prompt[:100]}...", fill="black", font=font)
        img.save(output_path)
        
        return str(output_path)

if __name__ == "__main__":
    # テスト
    adapter = AgentImageAdapter()
    
    # テストシーン
    test_characters = [
        {
            "name": "cameron",
            "position": "left",
            "shot_type": "bust",
            "emotion": "questioning",
            "dialogue": "ねぇタケル。成功する人と失敗する人の違い、なんだと思う？"
        },
        {
            "name": "takeru",
            "position": "right",
            "shot_type": "bust",
            "emotion": "surprised"
        }
    ]
    
    result = adapter.generate_scene_with_characters(
        scene_description="simple light blue gradient background (#B8E6F5 to #E8F7FC), minimal abstract geometric patterns",
        characters=test_characters
    )
    
    print(f"\nGenerated image: {result}")
