from PIL import Image, ImageDraw, ImageFont
import os
from pathlib import Path

class MediaOverlay:
    """
    画像に吹き出しとテキスト（縦書き対応）を合成するクラス
    """
    def __init__(self, font_path=None):
        # Macの標準フォントを使用（ヒラギノ角ゴ）
        if font_path and os.path.exists(font_path):
            self.font_path = font_path
        else:
            self.font_path = "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc"
            if not os.path.exists(self.font_path):
                # フォールバック
                self.font_path = "/System/Library/Fonts/Hiragino Sans GB.ttc"
        
    def add_speech_bubble(self, image_path, text, position="top_right", output_path=None):
        """
        画像に吹き出しとテキストを追加して保存する
        
        Args:
            image_path: 入力画像のパス
            text: 表示するテキスト（自動的に縦書き変換）
            position: 吹き出しの位置 (top_right, top_left, bottom_right, bottom_left, center)
            output_path: 出力先パス（Noneの場合は上書き）
        """
        try:
            img = Image.open(image_path).convert("RGBA")
            width, height = img.size
            draw = ImageDraw.Draw(img)
            
            # フォント設定
            font_size = int(height * 0.05) # 画面高さの5%
            try:
                font = ImageFont.truetype(self.font_path, font_size)
            except:
                print(f"Font load error: {self.font_path}, using default")
                font = ImageFont.load_default()

            # テキストの整形（縦書き用に改行）
            # ここでは簡易的に「10文字ごとに改行」などを入れるか、
            # あるいは描画時に1文字ずつ配置するロジックにする。
            
            # 吹き出しのサイズ計算
            # 簡易実装: 固定サイズまたはテキスト量に応じたサイズ
            bubble_w = int(width * 0.25)
            bubble_h = int(height * 0.4)
            
            # 吹き出しの位置決定
            padding = 20
            if position == "top_right":
                bx = width - bubble_w - padding
                by = padding
            elif position == "top_left":
                bx = padding
                by = padding
            elif position == "center":
                bx = (width - bubble_w) // 2
                by = (height - bubble_h) // 2
            else:
                bx = width - bubble_w - padding
                by = padding

            # 吹き出し描画（白塗りつぶし、黒枠）
            draw.ellipse([bx, by, bx + bubble_w, by + bubble_h], fill="white", outline="black", width=3)
            
            # 尻尾（Tail）の描画
            # positionに応じてキャラの方向へ尻尾を出すロジックが必要だが、
            # いったん楕円のみで実装（参考動画でも楕円がメイン）
            
            # テキスト描画（縦書き）
            self._draw_vertical_text(draw, text, bx, by, bubble_w, bubble_h, font)

            # 保存
            save_path = output_path or image_path
            img = img.convert("RGB") # JPG保存なども考慮してRGBに戻す
            img.save(save_path)
            print(f"Overlay saved to {save_path}")
            return True
            
        except Exception as e:
            print(f"Overlay failed: {e}")
            return False

    def _draw_vertical_text(self, draw, text, bx, by, bw, bh, font):
        """
        縦書きテキストを描画する
        """
        # テキスト設定
        line_spacing = font.size * 0.2
        char_spacing = 0
        
        # 簡易的な行分割（指定文字数で折り返し）
        max_chars_per_col = 8
        lines = []
        current_line = ""
        for char in text:
            current_line += char
            if len(current_line) >= max_chars_per_col:
                lines.append(current_line)
                current_line = ""
        if current_line:
            lines.append(current_line)
            
        # 右から左へ描画
        # 開始X座標: 吹き出しの右側（マージン考慮）
        start_x = bx + bw - (bw * 0.2) 
        start_y = by + (bh * 0.2)
        
        current_x = start_x
        
        for line in lines:
            current_y = start_y
            for char in line:
                # 文字描画
                # 句読点の位置調整などはここでやる
                if char in ["。", "、"]:
                    draw.text((current_x + font.size*0.6, current_y - font.size*0.6), char, font=font, fill="black")
                else:
                    draw.text((current_x, current_y), char, font=font, fill="black")
                
                current_y += font.size + char_spacing
            
            # 次の行へ（左に移動）
            current_x -= (font.size + line_spacing)

if __name__ == "__main__":
    # テスト
    overlay = MediaOverlay()
    # テスト用画像を作成する等の処理が必要
