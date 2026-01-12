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
    
    def __init__(self, output_dir=None):
        if output_dir:
            self.output_dir = Path(output_dir)
        else:
            self.output_dir = Path("generated_images")
        self.output_dir.mkdir(exist_ok=True, parents=True)
        self.request_file = self.output_dir / "image_generation_requests.json"
        
        # Gemini API設定
        api_key = os.getenv("GEMINI_API_KEY")
        self.gemini_enabled = bool(api_key)
        if self.gemini_enabled:
            genai.configure(api_key=api_key)
            # 画像生成モデル
            self.image_model = genai.GenerativeModel('gemini-3-pro-image-preview')
            # 画像解析モデル (Vision)
            self.vision_model = genai.GenerativeModel('gemini-2.0-flash')
        else:
            # Do not raise here; allow offline/placeholder mode.
            print("[AgentImageAdapter] Warning: GEMINI_API_KEY not set. Running in offline/placeholder mode.")
            self.image_model = None
            self.vision_model = None
        
        # キャラクター参照画像のパス
        self.char_refs = {
            "cameron": Path("assets/chars/cameron/default.png"),
            "takeru": Path("assets/chars/takeru/default.png")
        }
        
        # Load Config Override (Characters & Backgrounds)
        try:
            if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                    # Load Characters
                    for char in config.get("characters", []):
                        name = char.get("internal_id")
                        img_path = char.get("image_path")
                        if name and img_path:
                            self.char_refs[name] = Path(img_path)
                            print(f"[AgentImageAdapter] Loaded custom image for {name}: {img_path}")
                            
                            
        except Exception as e:
            print(f"Warning: Failed to load image config: {e}")
            
        # 背景アセットのパス (Clean up: No structured background list needed anymore)
        self.bg_refs = {}

        # スタイルガイド（参考動画スタイル）
        self.style_guide = (
            "chibi anime style, simplified character design, 2.5 head-to-body ratio, "
            "large expressive eyes, round face, deformed proportions, "
            "clean lines, soft pastel colors, educational manga aesthetic, "
            "flat 2D illustration, cute and approachable style"
        )
    
    def _create_text_reference_image(self, text: str) -> Image.Image:
        """
        台本テキストを大きく明瞭に描画した参照画像を生成
        AIがこの「お手本」を見ながらテキストを正確に描画する
        
        Args:
            text: 描画するテキスト
            
        Returns:
            PIL Image object
        """
        # 画像サイズ（横長）
        img = Image.new('RGB', (1400, 300), color='white')
        draw = ImageDraw.Draw(img)
        
        # 日本語フォント（システムフォント使用）
        try:
            # macOSのヒラギノ角ゴシック
            font = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", 70)
        except:
            try:
                # フォールバック: Noto Sans CJK
                font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 70)
            except:
                # 最終フォールバック
                font = ImageFont.load_default()
        
        # テキストを中央に配置
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        x = (1400 - text_width) // 2
        y = (300 - text_height) // 2
        
        # 黒文字で描画
        draw.text((x, y), text, fill='black', font=font)
        
        return img
    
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
        
        # 既に存在する場合はスキップ（キャッシュを無効化してコメントアウト）
        # if output_path.exists():
        #     print(f"[AgentImageAdapter] File exists, using existing: {output_path}")
        #     return str(output_path)
            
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
            generated_image = self._generate_with_gemini(prompt, reference_images, characters)
            
            if generated_image:
                # 画像を保存
                generated_image.save(output_path)
                print(f"  ✓ Image generated successfully: {output_path}")

                # ★ スマート配置解析の実行
                self._analyze_image_layout(output_path)
                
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
    
    def _analyze_image_layout(self, image_path: Path):
        """
        生成された画像を解析し、吹き出し配置用のレイアウト情報を生成・保存する
        """
        try:
            print(f"    [AgentImageAdapter] Analyzing image layout for {image_path.name}...")
            img = Image.open(image_path)
            
            prompt = """
            Analyze this image for manga comic layout.
            Identify the character's face location and safe areas for speech bubble placement.
            Prevent text from overlapping the character's face.
            
            Return the result strict JSON format with NO markdown formatting:
            {
              "face_box": [x, y, width, height],
              "bubble_center": [x, y],
              "position": "left" or "right" or "center" (character's position)
            }
            """
            
            response = self.vision_model.generate_content([prompt, img])
            text = response.text
            # Remove Markdown code blocks if present
            if "```json" in text:
                text = text.replace("```json", "").replace("```", "")
            
            data = json.loads(text)
            
            # Save sidecar JSON
            sidecar_path = image_path.with_suffix('.layout.json')
            with open(sidecar_path, "w") as f:
                json.dump(data, f, indent=2)
            
            print(f"    ✓ Layout analysis saved: {sidecar_path.name}")
            
        except Exception as e:
            print(f"    ⚠️ Warning: Layout analysis failed, will use fallback logic. Error: {e}")

    def _split_dialogue_smartly(self, text: str, max_chars=20) -> List[str]:
        """
        セリフを自然な位置で分割する (Advanced Japanese Semantic Splitting)
        文節（助詞、句読点）を考慮して読みやすい改行を行う
        """
        import re
        
        # 短いセリフは分割しない
        if len(text) <= max_chars:
            return [text]

        chunks = []
        current_chunk = ""
        
        # 改行を入れるべき助詞・記号のパターン
        # 1. 強い区切り: 句読点、感嘆符
        # 2. 中程度の区切り: 接続助詞（〜が、〜けど、〜ので）、並立助詞（〜とか、〜や）
        # 3. 弱い区切り: 格助詞（〜は、〜を、〜に） ※ただしこれらは直後で切ると不自然な場合もあるので、ある程度の長さが必要
        
        # 処理単位: 1文字ずつではなく、文節単位で切り出したいが、簡易的にRegexで候補を探す
        
        # まず文全体を「強い区切り」で分割検討
        # split by 。！？
        sentences = re.split(r'([。！？!?])', text)
        # re.split capture group keeps delimiter. Merge them back.
        merged_sentences = []
        temp = ""
        for s in sentences:
            if s in ["。", "！", "？", "!", "?"]:
                temp += s
                merged_sentences.append(temp)
                temp = ""
            else:
                if temp: merged_sentences.append(temp)
                temp = s
        if temp: merged_sentences.append(temp)

        for sentence in merged_sentences:
            if not sentence: continue
            
            # まだ長いなら、読点「、」で分割
            if len(sentence) > max_chars:
                sub_parts = re.split(r'([、])', sentence)
                # Merge back
                merged_commas = []
                temp_c = ""
                for s in sub_parts:
                    if s == "、":
                        temp_c += s
                        merged_commas.append(temp_c)
                        temp_c = ""
                    else:
                        if temp_c: merged_commas.append(temp_c)
                        temp_c = s
                if temp_c: merged_commas.append(temp_c)
                
                for part in merged_commas:
                    if len(part) > max_chars:
                        # まだ長いなら、助詞レベルで強制分割トライ
                        # ある程度の塊（6文字以上）の後の助詞で改行
                        # Lookbehind is hard in simple regex, so we scan.
                        # Try to split after particles: は, が, を, に, で, と, も, から, より, へ
                        # but only if current line is getting long.
                        
                        # 単純な戦略: 
                        # 10文字目以降にある最初の「助詞」の後ろで切る。
                        # もしなければ、max_charsで強制切断。
                        
                        current_part = part
                        while len(current_part) > max_chars:
                            # Search for particle split point between 5 and max_chars
                            search_zone = current_part[5:max_chars]
                            # Priority particles
                            match = re.search(r'(は|が|を|に|で|と|も|から|けど|ので|ね|よ)(?!([あ-ん]))', search_zone)
                            
                            cut_index = -1
                            if match:
                                # Found a particle to split after
                                # match.end() is relative to search_zone start (5)
                                cut_index = 5 + match.end()
                            else:
                                # No good particle, try any Hiragana->Kanji/Katakana boundary? Too complex.
                                # Just split at max_chars
                                cut_index = max_chars
                                
                            chunks.append(current_part[:cut_index])
                            current_part = current_part[cut_index:]
                            
                        if current_part:
                            chunks.append(current_part)
                    else:
                        chunks.append(part)
            else:
                chunks.append(sentence)

        # Post-processing: Merge very short chunks to previous if possible
        final_chunks = []
        current_build = ""
        
        for c in chunks:
            if not current_build:
                current_build = c
            else:
                if len(current_build) + len(c) <= max_chars:
                    current_build += c
                else:
                    final_chunks.append(current_build)
                    current_build = c
        if current_build:
            final_chunks.append(current_build)
            
        return final_chunks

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
                # リストのインデックスではなく、position属性を信頼する
                # デフォルト値は安全策としてインデックスベースにするが、基本は属性値を使用
                default_side = "left" if i == 0 else "right"
                side = char.get("position", default_side)
                
                pose = self._get_dynamic_pose(char.get("emotion", "normal"), char.get("dialogue", ""))
                
                char_desc = (
                    f"{char['name']} on {side} side of frame, "
                    f"filling {side} half, "
                    f"{pose}, "
                    f"{char.get('emotion', 'normal')} expression"
                )
                if char == speaking_char and char.get("dialogue"):
                    dialogue_text = char['dialogue']
                    char_desc += (
                        f", saying: \"{dialogue_text}\", "
                        f"CRITICAL: {char['name']} is speaking, "
                        f"open mouth slightly, expressive face"
                    )
                char_parts.append(char_desc)
            
            char_section = ", ".join(char_parts) + ", facing each other, dynamic conversation composition"
        
        # 5. 吹き出し配置 (AI Native)
        # Python合成ではなく、画像生成モデルに直接描画させる
        bubble_section = ""
        
        # 発言しているキャラクターがいれば、そのセリフを吹き出しとして指定
        # speaking_char変数が上のスコープで定義されているか確認が必要だが、
        # ここではcharactersリストを再走査して最も重要なセリフを特定する
        
        speaking_char = None
        for char in characters:
            if char.get("dialogue"):
                speaking_char = char
                break
        
        if speaking_char:
            dialogue_text = speaking_char['dialogue']
            
            # Python側でセリフを物理的に分割（ハルシネーション・ループ防止）
            # 長いセリフをAIに任せずに、ここで明確なチャンクに分ける
            chunks = self._split_dialogue_smartly(dialogue_text)
            
            bubble_instructions = []
            for i, chunk in enumerate(chunks):
                bubble_instructions.append(f"    Bubble {i+1}: Write EXACTLY \"{chunk}\"")
            
            bubble_count = len(chunks)
            bubble_instruction_text = "\n".join(bubble_instructions)
            
            # Get non-speaking character names for negative instruction
            non_speaking_chars = [char['name'] for char in characters if char != speaking_char]
            non_speaking_names = ", ".join(non_speaking_chars) if non_speaking_chars else ""
            
            # 吹き出し生成プロンプト
            bubble_section = (
                f"Speech bubbles coming from {speaking_char['name']}'s mouth ONLY. "
            )
            
            # Add negative instruction if there are other characters
            if non_speaking_names:
                bubble_section += (
                    f"CRITICAL: {non_speaking_names} is NOT speaking and must NOT have any speech bubbles. "
                )
            
            bubble_section += (
                f"Generate EXACTLY {bubble_count} separate speech bubble(s) connected to {speaking_char['name']} only. "
                f"Content for each bubble:\n{bubble_instruction_text}\n"
                f"CRITICAL RULES:\n"
                f"1. Write EXACTLY the text assigned to each bubble above.\n"
                f"2. Do NOT repeat text. Do NOT loop text (e.g. 'tatata').\n"
                f"3. Do NOT merge text. Keep them in separate bubbles.\n"
                f"4. The speech bubbles must be connected ONLY to {speaking_char['name']}.\n"
                f"5. NO extra bubbles in the background. NO empty bubbles."
            )
        else:
            bubble_section = "no speech bubbles, no text in speech bubbles"
            
        # 6. プロンプト組み立て
        # Negatives: 思考の吹き出し、図解内の吹き出し、余計なテキストを禁止
        negative_hints = (
            "thinking cloud, internal monologue, ambient text, sound effects, subtitles, "
            "duplicate text, repeated text, glitchy text, "
            "empty speech bubbles, multiple speech bubbles, chat bubbles in background, infographics with text bubbles, "
            "wrong characters, misspelled text, incorrect kanji, garbled text, modified text, paraphrased text"
        )
        
        prompt = (
            f"{composition}, {background}, {lighting}, {char_section}, {bubble_section}, "
            f"{style}, comic book style, high quality illustration, text rendering, masterpiece. "
            f"Negative constraints: {negative_hints}"
        )
        
        return prompt
    
    def _get_detailed_background(self, scene_description: str, characters: List[Dict] = None) -> str:
        """
        インテリジェントな背景生成
        セリフの意図を分析し、適切な背景を生成
        """
        # scene_descriptionが空文字列の場合、セリフから背景を生成
        # scene_descriptionが指定されている場合でも、シンプル/デフォルト系なら
        # 内容からのイラスト生成を試みる（上書き許可）
        is_simple_bg = False
        if scene_description:
            lower_desc = scene_description.lower()
            if any(k in lower_desc for k in ["simple", "gradient", "minimal", "clean", "color:", "black background"]):
                is_simple_bg = True
        
        # 指定なし、またはシンプル背景の場合は動的生成を試行
        if not scene_description or scene_description == "" or is_simple_bg:
            # キャラクターがいない場合はシンプルな背景 (指定があればそれを使う)
            if not characters:
                return scene_description if scene_description else self._get_simple_classroom_background("")
            
            # 背景イラストが必要かを判定
            if self._should_have_background_illustration(characters):
                # セリフの意図を分析
                intent_type, dialogue = self._analyze_dialogue_intent(characters)
                
                # 意図に応じて背景を生成
                if intent_type == "educational":
                    illustration = self._generate_educational_illustration(dialogue)
                    if illustration:
                        print(f"    [AgentImageAdapter] Generated educational illustration override: {illustration[:50]}...")
                        return illustration
                elif intent_type == "imagination":
                    illustration = self._generate_imagination_illustration(dialogue)
                    if illustration:
                        print(f"    [AgentImageAdapter] Generated imagination illustration override: {illustration[:50]}...")
                        return illustration
            
            # 動的生成が不要または失敗した場合
            # 元の指定があればそれを返す、なければデフォルト
            if scene_description:
                return scene_description
            return self._get_simple_classroom_background("")
        
        # 具体的で複雑な指定がある場合はそのまま使用
        return scene_description
    
    def _should_have_background_illustration(self, characters: List[Dict]) -> bool:
        """
        背景イラストが必要かを判定
        """
        # セリフを結合
        dialogue = " ".join([c.get("dialogue", "") for c in characters])
        
        # 短い会話（30文字未満）→ 不要
        if len(dialogue) < 30:
            return False
        
        # 説明的セリフ → 必要
        if self._is_explanatory_dialogue(dialogue):
            return True
        
        # 想像・思考セリフ → 必要
        if self._is_imaginative_dialogue(dialogue):
            return True
        
        return False
    
    def _is_explanatory_dialogue(self, dialogue: str) -> bool:
        """説明的なセリフかを判定"""
        # 長いセリフは基本的に説明とみなす
        if len(dialogue) > 60:
            return True

        explanatory_words = [
            # 説明・解説
            "つまり", "例えば", "だから", "実は", "なぜなら", "具体的には",
            "要するに", "簡単に言うと", "言い換えると", "詳しく言うと",
            # 科学的説明
            "という", "によって", "を使って", "で行われる", "が含まれ",
            "作られる", "分解", "合成", "反応", "プロセス",
            # 教育的表現
            "重要", "大切", "役割", "機能", "仕組み", "構造", "ポイント",
            # 一般的な概念
            "こと", "もの", "違い", "特徴", "傾向", "理由", "原因", "結果",
            "社会", "世界", "人間", "心理", "思考", "行動", "習慣",
            # 文末表現（説明口調）
            "んだ", "のだ", "のです", "ますね", "でしょう",
            # 宇宙関連
            "光年", "銀河", "ブラックホール", "暗黒物質", "暗黒エネルギー",
            "観測可能", "直径", "宇宙", "天体", "恒星",
            "惑星", "太陽系", "星雲", "重力"
        ]
        return any(word in dialogue for word in explanatory_words)
    
    def _is_imaginative_dialogue(self, dialogue: str) -> bool:
        """想像・思考のセリフかを判定"""
        imaginative_words = [
            # 推測・想像
            "だよな", "かな", "だろう", "想像", "もしかして", "きっと",
            "かもしれない", "みたい", "ような", "っぽい",
            # 思考・疑問
            "不思議", "すごい", "面白い", "驚き"
        ]
        return any(word in dialogue for word in imaginative_words)
    
    def _analyze_dialogue_intent(self, characters: List[Dict]) -> tuple:
        """
        セリフの意図を分析
        Returns: (intent_type, dialogue)
        """
        for char in characters:
            dialogue = char.get("dialogue", "")
            
            if not dialogue:
                continue
            
            # 説明的セリフ（キャラクターに関係なく）
            if self._is_explanatory_dialogue(dialogue):
                return ("educational", dialogue)
            
            # 想像・思考（キャラクターに関係なく）
            if self._is_imaginative_dialogue(dialogue):
                return ("imagination", dialogue)
        
        return ("simple", "")
    
    def _generate_educational_illustration(self, dialogue: str) -> str:
        """
        セリフの内容に基づき、動的に教育的イラストを生成
        ユーザー要望: 名詞を抽出して、その説明を視覚化する
        """
        return (
            f"BACKGROUND: Detailed illustration visually explaining the content of this dialogue: \"{dialogue}\". "
            "Analyze the text, extract key concrete nouns (e.g. money, cells, machines, historical buildings) and "
            "visualize them as the clear, dominant background scenery or an infographic diagram. "
            "If the text explains a mechanism or relationship, visualize that structure. "
            "Style: Educational textbook illustration, high quality. "
            "CRITICAL: Background labels must be SHORT NOUNS ONLY (e.g. 'Money', 'History'). "
            "DO NOT write sentences in the background. "
            "ALL TEXT MUST BE JAPANESE ONLY. NO ENGLISH TEXT. "
            "characters in front of illustration, "
            "soft colors, professional presentation style"
        )
    
    def _generate_imagination_illustration(self, dialogue: str) -> str:
        """
        想像や思考を表すイラスト
        """
        # 宇宙の広さ
        if "宇宙" in dialogue and ("広い" in dialogue or "大きい" in dialogue):
            return (
                "BACKGROUND: Dreamy imagination illustration filling entire background: "
                "Vast starry space with multiple galaxies, "
                "nebulae and cosmic clouds, "
                "sense of infinite scale, "
                "soft glowing stars, "
                "pastel cosmic colors (purple, blue, pink), "
                "thought bubble aesthetic, "
                "characters in front of illustration"
            )
        
        # 未来の想像
        elif "未来" in dialogue or "これから" in dialogue:
            return (
                "BACKGROUND: Futuristic imagination illustration filling entire background: "
                "Advanced technology and innovation imagery, "
                "holographic displays, "
                "futuristic cityscape, "
                "bright optimistic colors, "
                "characters in front of illustration"
            )
        
        return None
    
    def _get_simple_classroom_background(self, scene_description: str) -> str:
        """
        シンプルな青グラデーション背景
        雑談や会話のキャッチボールに使用
        """
        return (
            "simple light blue gradient background (color: #B8E6F5 to #E8F7FC), "
            "minimal abstract geometric patterns, "
            "soft and clean atmosphere"
        )
    
    def _get_dynamic_pose(self, emotion: str, dialogue: str) -> str:
        """
        感情とセリフから動的なポーズを決定
        """
        if not dialogue:
            return "standing naturally, slight gesture"
        
        # セリフの特徴から判定
        if "！" in dialogue or "!!" in dialogue:
            return "hand gesturing emphatically, excited dynamic pose, energetic gesture"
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
        # キャラクター参照（最優先）
        for char in characters:
            name = char.get("name")
            
            # 1. Direct path from character data (Manual Mode support)
            direct_path = char.get("image_path")
            if direct_path:
                p = Path(direct_path)
                if p.exists() and name not in seen:
                    references.append(p)
                    seen.add(name)
                    print(f"  [AgentImageAdapter] Using direct reference for {name}: {p}")
                    continue
            
            # 2. Internal Name Mapping (Auto Mode support)
            if name and name in self.char_refs and name not in seen:
                ref_path = self.char_refs[name]
                if ref_path.exists():
                    references.append(ref_path)
                    seen.add(name)
                else:
                    print(f"  ⚠ Warning: Reference image not found for {name}: {ref_path}")
        
        # 背景参照（オプション）
        # もしグローバル上書き設定の背景画像があれば、それを常に使用する
        global_bg_path = Path("assets/bg/custom_override.png")
        if global_bg_path.exists():
             references.append(global_bg_path)
             print(f"  [AgentImageAdapter] Using global background override: {global_bg_path}")
        else:
             # フォールバック: 特に何もしない（AIのテキスト生成に任せる）
             pass
        
        # キャラクターがいるのに参照画像がない場合は警告
        if characters and not references:
            char_names = [c.get('name') for c in characters]
            print(f"  ⚠ ERROR: No reference images found for characters: {char_names}")
        
        return references
    
    def _generate_with_gemini(self, prompt: str, reference_images: List[Path], characters: List[Dict] = None) -> Optional[Image.Image]:
        """
        Gemini APIを使用して画像を生成
        参照画像を最優先し、キャラクターの一貫性を確保
        
        Args:
            prompt: 画像生成プロンプト
            reference_images: 参照画像のパスリスト
            characters: キャラクター情報（テキスト参照画像生成用）
            
        Returns:
            生成された画像（PIL Image）、失敗時はNone
        """
        try:
            # If Gemini not enabled, skip API call and let caller generate placeholder
            if not getattr(self, "gemini_enabled", False) or not self.image_model:
                print("    [AgentImageAdapter] Gemini not enabled - skipping remote image generation.")
                return None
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
                    "Please reflect the characters shown in the reference images above into the generated image. "
                    "Maintain the character's key features (hair color, clothing style, face) while adapting them to the new pose and expression."
                )
                
                # 構造化された指示
                # 構造化された指示 (Defaults restored)
                structured_instruction = (
                    "RULES:\\n"
                    "1. Character appearance: Match reference images significantly.\\n"
                    "2. Hair/Eyes: Keep consistent with reference.\\n"
                    "3. Clothing: Keep consistent with reference.\\n"
                    "4. Expression: Adapt to the scene description.\\n"
                    f"{prompt}"
                )
                
                # プロンプト構造: キャラクター参照 → 指示
                contents = [
                    *ref_image_objects,  # キャラクター参照
                    "CHARACTER REFERENCE: Use these designs exactly. " + natural_instruction,
                ]
                
                # テキスト参照画像の生成（ローカルPython処理・コスト0）
                has_dialogue = any(char.get("dialogue") for char in characters)
                if has_dialogue:
                    try:
                        dialogue_text = next(char.get("dialogue") for char in characters if char.get("dialogue"))
                        # 30文字程度で改行を入れる
                        display_text = ""
                        for i in range(0, len(dialogue_text), 20):
                            display_text += dialogue_text[i:i+20] + "\n"
                            
                        text_ref_image = self._create_text_reference_image(display_text)
                        
                        contents.extend([
                            text_ref_image,
                            "TEXT LAYOUT REFERENCE (VISUAL GUIDE ONLY):",
                            "The image above shows the TEXT CONTENT to write.",
                            "DO NOT copy the white background or font style.",
                            "ONLY copy the text characters EXACTLY as shown into the speech bubble.",
                            "Write the text clearly inside the speech bubble."
                        ])
                        print(f"    Added text reference image for: {dialogue_text[:20]}...")
                    except Exception as e:
                        print(f"    Warning: Failed to create text ref image: {e}")
                
                contents.extend([
                    structured_instruction,
                    "REFERENCE IMAGES FOR CONFIRMATION:",
                    *ref_image_objects   # 念押し
                ])
                
                print(f"    Generating with {len(ref_image_objects)} character refs")
                
                # 適応的Temperature: テキスト描画の安定性を最優先
                if has_dialogue:
                    # テキストがある場合は極めて低いtemperatureを設定
                    # ハルシネーション（ループ、繰り返し）を徹底的に抑える
                    temperature = 0.1
                else:
                    temperature = 0.4  # テキストなし → 多少の創造性
                
                print(f"    Using adaptive temperature: {temperature}")
                
                response = self.image_model.generate_content(
                    contents,
                    generation_config={
                        "temperature": temperature,
                    },
                    safety_settings={
                        "HARM_CATEGORY_DANGEROUS_CONTENT": "BLOCK_NONE",
                        "HARM_CATEGORY_HATE_SPEECH": "BLOCK_NONE",
                        "HARM_CATEGORY_HARASSMENT": "BLOCK_NONE",
                        "HARM_CATEGORY_SEXUALLY_EXPLICIT": "BLOCK_NONE",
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
