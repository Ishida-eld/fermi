import os
from PIL import Image, ImageOps, ImageDraw, ImageFont
from agent_image_adapter import AgentImageAdapter

class VisualEngine:
    def __init__(self, asset_base="assets"):
        self.asset_base = asset_base
        self.canvas_size = (1920, 1080)
        
        # Default assets
        self.default_bg = os.path.join(asset_base, "bg", "classroom_day.png")
        self.char_paths = {
            "Main_A": os.path.join(asset_base, "chars", "rin"),
            "Main_B": os.path.join(asset_base, "chars", "kenji")
        }
        
        # Image generation adapter (Agent-driven)
        self.image_generator = AgentImageAdapter()

    def _load_image(self, path):
        if os.path.exists(path):
            return Image.open(path).convert("RGBA")
        return None

    def _resize_char(self, img, scale=0.9):
        # Resize character to fit height, keep aspect ratio
        target_h = int(self.canvas_size[1] * scale)
        ratio = target_h / img.height
        target_w = int(img.width * ratio)
        return img.resize((target_w, target_h), Image.Resampling.LANCZOS)

    def generate_composite_from_segment(self, segment):
        """
        segments.jsonのセグメントから画像を生成（新方式）
        """
        visual = segment.get("visual", {})
        layout = visual.get("layout", "TALKING_HEAD")
        
        if layout == "INSERT_IMAGE_WITH_CHAR":
            return self._generate_insert_image_layout(visual)
        elif layout == "FULL_TEXT_BLACK":
            return self._generate_text_black_layout(visual)
        elif layout == "TALKING_HEAD":
            return self._generate_talking_head_layout(visual)
        else:
            # Fallback
            return self._generate_talking_head_layout(visual)
    
    def _generate_insert_image_layout(self, visual):
        """
        挿絵+キャラ小窓レイアウト
        """
        insert_config = visual.get("insert_image", {})
        char_config = visual.get("character_overlay", {})
        
        # 1. 挿絵を生成
        prompt = insert_config.get("prompt", "")
        negative = insert_config.get("negative", "")
        
        if prompt:
            img_path = self.image_generator.generate_image(
                prompt, 
                negative,
                output_filename=f"insert_{hash(prompt) % 10000}.png"
            )
            canvas = self._load_image(img_path)
            if canvas:
                canvas = canvas.resize(self.canvas_size, Image.Resampling.LANCZOS)
            else:
                canvas = Image.new("RGBA", self.canvas_size, "white")
        else:
            canvas = Image.new("RGBA", self.canvas_size, "white")
        
        # 2. キャラを小窓として重ねる
        if char_config:
            role = char_config.get("role", "Main_A")
            asset_name = char_config.get("asset", "main_a_normal.png")
            position = char_config.get("position", "bottom_left")
            scale = char_config.get("scale", 0.3)
            
            char_path = os.path.join(self.asset_base, "chars", role.lower().replace("_", ""), asset_name.split("_", 2)[-1])
            char_img = self._load_image(char_path)
            
            if char_img:
                char_img = self._resize_char(char_img, scale)
                
                # Position calculation
                if position == "bottom_left":
                    x, y = 50, self.canvas_size[1] - char_img.height - 50
                elif position == "bottom_right":
                    x, y = self.canvas_size[0] - char_img.width - 50, self.canvas_size[1] - char_img.height - 50
                else:
                    x, y = 50, self.canvas_size[1] - char_img.height - 50
                
                canvas.paste(char_img, (x, y), char_img)
        
        return canvas
    
    def _generate_text_black_layout(self, visual):
        """
        黒背景+テキスト強調レイアウト
        """
        canvas = Image.new("RGBA", self.canvas_size, "black")
        text = visual.get("text_overlay", "")
        
        if text:
            draw = ImageDraw.Draw(canvas)
            try:
                font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 100)
            except:
                font = ImageFont.load_default()
            
            bbox = draw.textbbox((0, 0), text, font=font)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            
            x = (self.canvas_size[0] - text_w) // 2
            y = (self.canvas_size[1] - text_h) // 2
            
            draw.text((x, y), text, fill="white", font=font)
        
        return canvas
    
    def _generate_talking_head_layout(self, visual):
        """
        通常の会話レイアウト
        """
        bg_id = visual.get("background", "classroom")
        bg_path = os.path.join(self.asset_base, "bg", f"{bg_id}.png")
        
        background = self._load_image(bg_path)
        if not background:
            background = self._load_image(self.default_bg)
        
        if background:
            background = background.resize(self.canvas_size, Image.Resampling.LANCZOS)
        else:
            background = Image.new("RGBA", self.canvas_size, "white")
        
        # キャラクターを配置
        characters = visual.get("characters", [])
        for char_def in characters:
            role = char_def.get("role")
            asset_name = char_def.get("asset", "default.png")
            pos = char_def.get("position", "left")
            
            char_path = os.path.join(self.asset_base, "chars", role.lower().replace("_", ""), asset_name.split("_", 2)[-1])
            char_img = self._load_image(char_path)
            
            if char_img:
                char_img = self._resize_char(char_img)
                
                x_pos = 100 if pos == "left" else self.canvas_size[0] - char_img.width - 100
                background.paste(char_img, (x_pos, self.canvas_size[1] - char_img.height), char_img)
        
        return background

    # 旧メソッド（後方互換性のため残す）
    def generate_composite(self, segment):
        """
        旧形式のセグメントから画像を生成（後方互換性）
        """
        # 新形式に委譲
        return self.generate_composite_from_segment(segment)

if __name__ == "__main__":
    # Test
    import json
    engine = VisualEngine()
    
    # segments.jsonを読み込んでテスト
    with open("segments.json", "r", encoding="utf-8") as f:
        segments = json.load(f)
    
    if segments:
        test_segment = segments[0]
        img = engine.generate_composite_from_segment(test_segment)
        img.save("test_segment_composite.png")
        print("Test composite saved to test_segment_composite.png")
