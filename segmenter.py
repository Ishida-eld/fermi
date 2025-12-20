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
    
    def __init__(self):
        # キャラクター名マッピング
        self.char_mapping = {
            "Cameron": "cameron",
            "Takeru": "takeru",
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
            "blackboard": "clean dark green blackboard background with wooden frame, educational setting"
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
        
        # 0. 図解のみ（純粋イラスト）
        # キャラなしで説明する場合（概念、メタファー、全体像）
        if any(keyword in text for keyword in ["例えば", "イメージ", "世界観", "全体像", "想像", "概念", "図で言うと"]):
             return "PURE_ILLUSTRATION", f"conceptual illustration matching text: '{text}', symbolic, minimalist style"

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
        # 場所の移動、雰囲気、教室全体など
        if any(keyword in text for keyword in ["教室", "部屋", "全体", "雰囲気", "どこか", "行く", "帰る", "シーン"]):
             return "LONG_SHOT", "wide angle shot of a modern clean classroom, showing spaciousness"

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
            if desc_override:
                # データ可視化などで具体的な指示がある場合
                scene_desc = desc_override
                background = "custom_infographic" 
            else:
                background = self._determine_background(layout, bg_hint)
                scene_desc = self.scene_descriptions.get(background, self.scene_descriptions["simple_blue"])
            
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
    
    def _build_characters(self, speaker, emotion, dialogue, layout):
        """
        シーンに登場するキャラクター情報を構築
        """
        characters = []
        
        # レイアウトに応じてキャラクター配置を調整
        if layout == "SINGLE_CHARACTER_BUST":
            # 話者のみ、中央配置
            speaker_char = self.char_mapping.get(speaker)
            if speaker_char:
                char_info = {
                    "name": speaker_char,
                    "position": "center",
                    "shot_type": "bust",  # バストショット
                    "emotion": self._normalize_emotion(emotion),
                    "dialogue": dialogue
                }
                characters.append(char_info)
        
        elif layout == "FULL_BODY_GESTURE":
            # 話者のみ、全身
            speaker_char = self.char_mapping.get(speaker)
            if speaker_char:
                char_info = {
                    "name": speaker_char,
                    "position": "center",
                    "shot_type": "full_body",  # 全身ショット
                    "emotion": self._normalize_emotion(emotion),
                    "dialogue": dialogue
                }
                characters.append(char_info)
        
        elif layout == "TWO_CHARACTER_DIALOGUE":
            # 両キャラクター表示
            speaker_char = self.char_mapping.get(speaker)
            if speaker_char:
                char_info = {
                    "name": speaker_char,
                    "position": "left" if speaker == "Cameron" else "right",
                    "shot_type": "bust",
                    "emotion": self._normalize_emotion(emotion),
                    "dialogue": dialogue
                }
                characters.append(char_info)
            
            # 相手キャラクター（セリフなし）
            other_speaker = "Takeru" if speaker == "Cameron" else "Cameron"
            other_char = self.char_mapping.get(other_speaker)
            if other_char:
                char_info = {
                    "name": other_char,
                    "position": "right" if speaker == "Cameron" else "left",
                    "shot_type": "bust",
                    "emotion": "normal"
                }
                characters.append(char_info)
        
        elif layout == "DATA_VISUALIZATION":
            # キャラクターは小さく表示またはなし
            speaker_char = self.char_mapping.get(speaker)
            if speaker_char:
                char_info = {
                    "name": speaker_char,
                    "position": "side",  # 端に小さく
                    "shot_type": "small",
                    "emotion": self._normalize_emotion(emotion),
                    "dialogue": dialogue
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
                    "dialogue": dialogue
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
                    "dialogue": dialogue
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
