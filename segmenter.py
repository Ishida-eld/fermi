import json

class Segmenter:
    """
    台本（Script JSON）を受け取り、セグメント（映像指示）に変換する。
    参考動画スタイル: シンプルな背景、デフォルメキャラ、明確な吹き出し
    """
    
    # フェルミ風スタイルガイド（参考動画スタイル）
    BASE_STYLE = (
        "chibi anime style, simplified character design, 2.5 head-to-body ratio, "
        "large expressive eyes, round face, deformed proportions, "
        "clean lines, soft pastel colors, educational manga aesthetic, "
        "flat 2D illustration, cute and approachable style"
    )
    
    def __init__(self, job_dir="."):
        import os
        
        self.job_dir = job_dir
        self.speaker_configs = {}  # For Manual Script mode
        self.use_manual_mode = False
        
        # Try to load speaker_configs.json (Manual Script mode)
        speaker_configs_path = os.path.join(job_dir, "speaker_configs.json")
        if os.path.exists(speaker_configs_path):
            try:
                with open(speaker_configs_path, "r", encoding="utf-8") as f:
                    self.speaker_configs = json.load(f)
                    self.use_manual_mode = True
                    print(f"Loaded speaker configs for {len(self.speaker_configs)} speakers (Manual Mode)")
            except Exception as e:
                print(f"Warning: Failed to load speaker configs: {e}")
        
        # Load config.json for Auto mode (Cameron/Takeru)
        cameron_name = "Cameron"
        takeru_name = "Takeru"
        self.character_data = {}  # Store full character data including image_path
        
        try:
             if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                    for char in config.get("characters", []):
                        internal_id = char.get("internal_id")
                        custom_name = char.get("name")
                        image_path = char.get("image_path")
                        voice_id = char.get("voice_id")
                        
                        if internal_id:
                            # Store character data
                            self.character_data[internal_id] = {
                                "name": custom_name or internal_id.capitalize(),
                                "image_path": image_path,
                                "voice_id": voice_id
                            }
                            
                            # Update names for mapping (Auto mode)
                            if internal_id == "cameron":
                                cameron_name = custom_name or "Cameron"
                            elif internal_id == "takeru":
                                takeru_name = custom_name or "Takeru"
        except Exception as e:
            print(f"Warning: Failed to load character config: {e}")

        # キャラクター名マッピング (Auto mode only)
        self.char_mapping = {
            "Cameron": "cameron",
            "Takeru": "takeru",
            cameron_name: "cameron",
            takeru_name: "takeru",
            "先生": "cameron",
            "生徒": "takeru",
            "Display": None  # 特殊レイアウト
        }
        
        # 背景シーンのマッピング（参考動画スタイル: シンプルなグラデーション）
        # 背景シーンのマッピング（参考動画スタイル: シンプルなグラデーション）
        self.scene_descriptions = {
            "simple_blue": "simple light blue gradient background (color: #B8E6F5 to #E8F7FC), minimal abstract geometric patterns, soft and clean atmosphere",
            "simple_pink": "simple light pink gradient background (color: #FFD6E8 to #FFF0F5), warm and gentle atmosphere",
            "simple_room": "minimalist indoor setting, beige walls (color: #F5E6D3), simple floor, no furniture details, clean and simple",
            "abstract_pattern": "abstract pastel background with soft triangular patterns, light blue base (color: #B8E6F5)",
            "black": "simple black background",
            "blackboard": "clean dark green blackboard background with wooden frame, educational setting",
            # New Flexible Themes
            "Office": "modern bright office background, blurred background, professional atmosphere, daylight",
            "Cafe": "cozy cafe interior, warm lighting, blurred background, wooden furniture, relaxed atmosphere",
            "Living": "comfortable living room background, sofa and window, daytime, bright and airy",
            "Park": "outdoor park scene, green trees and blue sky, blurred background, nature, sunny day",
            "Cyber": "futuristic digital data background, blue and neon grid lines, high-tech analysis atmosphere",
            "Space": "abstract outer space background, stars and nebula, deep blue and purple, mystery"
        }
        
        # レイアウトタイプの定義
        self.layout_types = {
            "SINGLE_CHARACTER_BUST": "single character bust shot, centered, simple background",
            "TWO_CHARACTER_DIALOGUE": "two characters dialogue scene, left and right positioning",
            "FULL_BODY_GESTURE": "full body or 3/4 body shot, emphasizing gesture",
            "DATA_VISUALIZATION": "data/chart display with minimal character presence",
            "LECTURE_MODE": "character explaining in front of a blackboard",
            "LONG_SHOT": "wide angle shot showing characters and surroundings, smaller figures",
            "PURE_ILLUSTRATION": "illustration only, no characters, conceptual or metaphoric imagery"
        }
    
    def generate_segments(self, script):
        """
        台本からセグメントを生成
        
        Args:
            script: {"title": str, "segments": [{"speaker": str, "line": str, "emotion": str, "background": str}]}
        
        Returns:
            List of segment objects with visual instructions
        """
        segments = []
        
        for i, script_line in enumerate(script.get("segments", [])):
            # コンテキスト情報（前のセグメント）
            context = {
                "previous_speaker": segments[-1]["audio"]["speaker"] if segments else None
            }
            segment = self._interpret_line(script_line, i, context)
            segments.append(segment)
        
        return segments

    def _determine_layout_and_desc(self, script_line, context):
        """
        レイアウトとシーン説明のヒントを決定
        Returns: (layout_type, description_override)
        """
        text = script_line.get("line", "")
        speaker = script_line.get("speaker")
        
        # 1. データ・グラフ（円グラフ、割合）
        if any(k in text for k in ["%", "割", "パーセント", "倍", "円グラフ"]):
            desc = f"infographic background, educational chart showing data mentioned in text: '{text}', clear readable graphics"
            if "円グラフ" in text or "%" in text or "割" in text:
                desc += ", pie chart style"
            return "DATA_VISUALIZATION", desc

        # 2. 比較・図解（カレンダー、VS、違い）
        if any(k in text for k in ["違い", "比較", "VS", "対比", "スケジュール", "カレンダー", "毎日", "週に"]):
            if "カレンダー" in text or "毎日" in text or "週に" in text:
                desc = "infographic background, calendar or schedule illustration, showing consistency vs inconsistency"
            elif "違い" in text or "比較" in text:
                desc = "infographic background, comparison diagram, A vs B comparison style"
            else:
                desc = "infographic background, educational diagram"
            return "DATA_VISUALIZATION", desc

        # 3. 黒板・解説モード（重要ポイント、結論、まとめ）
        if any(keyword in text for keyword in ["重要", "ポイント", "結論", "まとめ", "つまり", "理由", "原則"]):
            return "LECTURE_MODE", None
            
        # 4. 引きの画（ロングショット）
        # 場所の移動、雰囲気など
        if any(keyword in text for keyword in ["部屋", "全体", "雰囲気", "どこか", "行く", "帰る", "シーン"]):
             return "LONG_SHOT", "wide angle shot showing characters in a simple, clean environment"

        # 5. ジェスチャー
        if any(keyword in text for keyword in ["指", "手", "腕", "ジェスチャー"]):
            return "FULL_BODY_GESTURE", None
        
        # 6. 対話シーン
        if context.get("previous_speaker") and context.get("previous_speaker") != speaker:
            return "TWO_CHARACTER_DIALOGUE", None
        
        # デフォルト
        return "SINGLE_CHARACTER_BUST", None
    
    def _determine_background(self, layout, bg_hint):
        """
        レイアウトに応じた背景を決定
        """
        if layout == "LECTURE_MODE":
            return "blackboard"
        elif layout == "DATA_VISUALIZATION":
            return "simple_blue"
        elif layout == "FULL_BODY_GESTURE":
            return "simple_room"
        elif bg_hint == "black":
            return "black"
        else:
            # デフォルト: シンプルなブルー
            return "simple_blue"
    
    def _interpret_line(self, script_line, index, context=None):
        """
        1つのセリフを解釈し、セグメントを生成（新形式）
        """
        speaker = script_line.get("speaker")
        line = script_line.get("line")
        emotion = script_line.get("emotion", "normal")
        bg_hint = script_line.get("background", "simple_blue")
        
        # 基本セグメント構造
        segment = {
            "segment_id": index,
            "audio": {
                "speaker": speaker,
                "text": line
            },
            "visual": {}
        }
        
        # Layout判定
        if speaker == "Display":
            # 黒背景+テキスト強調（章タイトルなど）
            segment["visual"] = {
                "layout": "FULL_TEXT_BLACK",
                "text_overlay": line,
                "character_overlay": None
            }
        else:
            # レイアウトとシーン詳細を自動判定
            layout, desc_override = self._determine_layout_and_desc(script_line, context or {})
            
            # 背景の決定
            # 背景の決定
            if desc_override:
                # データ可視化などで具体的な指示がある場合
                scene_desc = desc_override
                background = "custom_infographic" 
            else:
                # Check for flexible background theme from script
                bg_theme = script_line.get("background_theme")
                if bg_theme and bg_theme in self.scene_descriptions:
                    # Use the specific theme description
                    scene_desc = self.scene_descriptions[bg_theme]
                    # Append "chibi anime style background" to ensure consistency
                    scene_desc += ", anime style background illustration"
                    background = "custom_theme"
                else:
                    background = self._determine_background(layout, bg_hint)
                    scene_desc = ""
                    if background in self.scene_descriptions:
                         scene_desc = self.scene_descriptions[background]
            
            # キャラクター情報を構築
            characters = self._build_characters(speaker, emotion, line, layout)
            
            segment["visual"] = {
                "layout": "INTEGRATED_SCENE",
                "layout_type": layout,
                "scene_description": scene_desc,
                "characters": characters,
                "style": self.BASE_STYLE
            }
        
        return segment
    
    def _build_characters(self, speaker, emotion, line, layout):
        """
        キャラクター情報を構築
        柔軟なシーン構成: 一人喋りやリアクションは1人のみ表示
        """
        # リアクション判定
        is_reaction = self._is_reaction(line)
        
        # 一人喋り判定（長いセリフ）
        is_solo_explanation = len(line) > 80
        
        # Manual Mode: Use speaker_configs directly
        if self.use_manual_mode:
            # In Manual mode, speaker names are used as-is
            speaker_config = self.speaker_configs.get(speaker, {})
            voice_id = speaker_config.get("voice_id", 2)  # Default voice
            image_path = speaker_config.get("image_path")
            
            # For Manual mode, always show single speaker (simplified layout)
            char_info = {
                "name": speaker,  # Use speaker name directly
                "position": "center",
                "emotion": emotion,
                "image_path": image_path,
                "voice_id": voice_id,
                "dialogue": line  # [Fix] Added dialogue field to trigger text generation
            }
            return [char_info]
        
        # Auto Mode: Use traditional Cameron/Takeru mapping
        # 一人のみ表示する条件
        if is_reaction or is_solo_explanation:
            # 話者のみを表示
            # Priority: Explicit Mapping > Config Mapping > Fallback
            speaker_char = self.explicit_mapping.get(speaker)
            if not speaker_char:
                speaker_char = self.char_mapping.get(speaker)
            
            # Fallback for unknown speaker: Default to Cameron
            if not speaker_char:
                print(f"[Warning] Unknown speaker '{speaker}', defaulting to Cameron")
                speaker_char = "cameron"
                
            char_info = {
                "name": speaker_char,
                "position": "center",
                "shot_type": "bust",
                "emotion": self._normalize_emotion(emotion),
                "dialogue": line
            }
            # Add image_path if available
            if speaker_char and speaker_char in self.character_data:
                image_path = self.character_data[speaker_char].get("image_path")
                if image_path:
                    char_info["image_path"] = image_path
            return [char_info]
        
        # デフォルト: 両方のキャラクターを表示
        characters = []
        
        # レイアウトに応じたキャラクター配置
        if layout == "SINGLE_CHARACTER_BUST" or layout == "FULL_BODY_GESTURE":
            # 話者のみを中央に配置
            speaker_char = self.explicit_mapping.get(speaker)
            if not speaker_char:
                speaker_char = self.char_mapping.get(speaker)
            
            # Fallback for unknown speaker
            if not speaker_char:
                speaker_char = "cameron"

            if speaker_char:
                char_info = {
                    "name": speaker_char,
                    "position": "center",
                    "shot_type": "bust" if layout == "SINGLE_CHARACTER_BUST" else "full_body",
                    "emotion": self._normalize_emotion(emotion),
                    "dialogue": line
                }
                # Add image path
                if speaker_char in self.character_data:
                    image_path = self.character_data[speaker_char].get("image_path")
                    if image_path:
                         char_info["image_path"] = image_path
                characters.append(char_info)
        
        elif layout == "TWO_CHARACTER_DIALOGUE":
            # 常に「左：Takeru（聞き手）」「右：Cameron（解説役）」の順序で固定
            
            # 1. Takeru (Left)
            speaker_id = self.explicit_mapping.get(speaker)
            if not speaker_id:
                speaker_id = self.char_mapping.get(speaker)
            takeru_is_speaker = (speaker_id == "takeru")
            takeru_char = self.char_mapping.get("Takeru") # "takeru"
            
            if takeru_char:
                takeru_info = {
                    "name": takeru_char,
                    "position": "left",
                    "shot_type": "bust",
                    "emotion": self._normalize_emotion(emotion) if takeru_is_speaker else "normal"
                }
                # Add image_path if available
                if takeru_char in self.character_data:
                    image_path = self.character_data[takeru_char].get("image_path")
                    if image_path:
                        takeru_info["image_path"] = image_path
                if takeru_is_speaker:
                    takeru_info["dialogue"] = line
                characters.append(takeru_info)
            
            # 2. Cameron (Right)
            cameron_is_speaker = (speaker_id == "cameron")
            cameron_char = self.char_mapping.get("Cameron") # "cameron"
            
            if cameron_char:
                cameron_info = {
                    "name": cameron_char,
                    "position": "right",
                    "shot_type": "bust",
                    "emotion": self._normalize_emotion(emotion) if cameron_is_speaker else "normal"
                }
                # Add image_path if available
                if cameron_char in self.character_data:
                    image_path = self.character_data[cameron_char].get("image_path")
                    if image_path:
                        cameron_info["image_path"] = image_path
                if cameron_is_speaker:
                    cameron_info["dialogue"] = line
                characters.append(cameron_info)
        
        elif layout == "DATA_VISUALIZATION":
            # キャラクターは小さく表示またはなし
            speaker_char = self.char_mapping.get(speaker)
            if speaker_char:
                char_info = {
                    "name": speaker_char,
                    "position": "side",  # 端に小さく
                    "shot_type": "small",
                    "emotion": self._normalize_emotion(emotion),
                    "dialogue": line
                }
                characters.append(char_info)

        elif layout == "LECTURE_MODE":
            # 講師（通常Cameron）が黒板の前で解説
            speaker_char = self.char_mapping.get(speaker)
            if speaker_char:
                char_info = {
                    "name": speaker_char,
                    "position": "center",
                    "shot_type": "bust",
                    "emotion": "confident" if emotion == "normal" else self._normalize_emotion(emotion),
                    "dialogue": line
                }
                characters.append(char_info)
        
        elif layout == "LONG_SHOT":
            # 引きの画
            speaker_char = self.char_mapping.get(speaker)
            if speaker_char:
                char_info = {
                    "name": speaker_char,
                    "position": "center",
                    "shot_type": "full_body",
                    "emotion": "normal",
                    "dialogue": line
                }
                characters.append(char_info)
            
            # 相手も配置（小さく）
            other_speaker = "Takeru" if speaker == "Cameron" else "Cameron"
            other_char = self.char_mapping.get(other_speaker)
            if other_char:
                char_info = {
                    "name": other_char,
                    "position": "back_right" if speaker == "Cameron" else "back_left",
                    "shot_type": "full_body",
                    "emotion": "normal"
                }
                characters.append(char_info)
        elif layout == "PURE_ILLUSTRATION":
            # キャラなし
            pass

        return characters
    
    def _is_reaction(self, dialogue: str) -> bool:
        """
        リアクション・感想のセリフかを判定
        """
        reaction_words = [
            "えっ", "ええっ", "すごい", "信じられない",
            "驚き", "本当", "マジで", "やばい",
            "！？", "！！", "わあ", "おお",
            "へえ", "なるほど", "そうなんだ", "知らなかった"
        ]
        return any(word in dialogue for word in reaction_words)
    
    def _normalize_emotion(self, emotion):
        """
        感情表現を正規化
        """
        emotion_map = {
            "question": "questioning",
            "arrogant": "confident",
            "surprised": "surprised",
            "happy": "happy",
            "sad": "sad",
            "normal": "normal",
            "thinking": "thoughtful"
        }
        
        return emotion_map.get(emotion, "normal")

if __name__ == "__main__":
    # テスト
    segmenter = Segmenter()
    
    test_script = {
        "title": "Test",
        "segments": [
            {
                "speaker": "Cameron",
                "line": "ねぇタケル。成功する人と失敗する人の違い、なんだと思う？",
                "emotion": "question",
                "background": "simple_blue"
            },
            {
                "speaker": "Takeru",
                "line": "例えば、宇宙全体をイメージしてみてよ。",
                "emotion": "normal",
                "background": "simple_blue"
            },
            {
                "speaker": "Cameron",
                "line": "じゃあ、教室を出てどこかへ行きましょうか。",
                "emotion": "happy",
                "background": "simple_room"
            }
        ]
    }
    
    segments = segmenter.generate_segments(test_script)
    print(json.dumps(segments, indent=2, ensure_ascii=False))
