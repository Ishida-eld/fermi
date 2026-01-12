import unittest
from unittest.mock import MagicMock, patch
import os
import shutil
import sys

# 1. Setup Mock for moviepy BEFORE import
moviepy_mock = MagicMock()
# Provide attributes that are expected to be imported by "from moviepy import *"
# However, "from module import *" on a mock doesn't always work as expected in Python < 3.8 or depending on implementation.
# We will inject them manually after import if needed.
sys.modules['moviepy'] = moviepy_mock
sys.modules['visual_engine'] = MagicMock()

# 2. Import module under test
import video_assembler

# 3. Manually inject dependencies that might have failed to import via "*"
video_assembler.ImageClip = MagicMock()
video_assembler.AudioFileClip = MagicMock()
video_assembler.concatenate_videoclips = MagicMock()
video_assembler.concatenate_audioclips = MagicMock()
video_assembler.CompositeAudioClip = MagicMock()

class TestVoicePipeline(unittest.TestCase):
    def setUp(self):
        self.temp_dir = "temp_assets_debug"
        if not os.path.exists(self.temp_dir):
            os.makedirs(self.temp_dir)

    def tearDown(self):
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    @patch('video_assembler.TTSAdapter')
    def test_direct_voice_id_passing(self, MockTTS):
        """
        Verify that video_assembler extracts voice_id from segment and passes it to TTS.
        """
        # Setup Mock TTS
        mock_tts_instance = MockTTS.return_value
        mock_tts_instance.generate_audio.return_value = True
        
        # Setup specific mocks for this test run
        video_assembler.AudioFileClip.return_value.duration = 1.0
        video_assembler.ImageClip.return_value.with_duration.return_value = video_assembler.ImageClip.return_value
        video_assembler.concatenate_videoclips.return_value.duration = 5.0 # video total duration
        # BGM mock logic
        video_assembler.AudioFileClip.return_value.duration = 10.0 

        # Create a sample segment with embedded voice_id
        segments = [
            {
                "segment_id": 0,
                "audio": {
                    "speaker": "Guest",
                    "text": "Hello, I am Zundamon."
                },
                "visual": {
                    "layout": "INTEGRATED_SCENE",
                    "characters": [
                        {
                            "name": "Guest",
                            "voice_id": 3, # Zundamon ID
                            "image_path": "/path/to/zundamon.png",
                            "position": "center"
                        }
                    ],
                    "generated_image_path": "dummy_debug.png"
                }
            }
        ]
        
        # Create dummy image
        with open("dummy_debug.png", "w") as f: f.write("dummy")
        
        # Run build_video
        try:
            video_assembler.build_video(segments, output_filename="debug_output.mp4", temp_dir=self.temp_dir)
        except Exception as e:
            print(f"Ignored runtime error: {e}")
            pass
            
        # Verify TTS call
        print("\nChecking TTS calls...")
        speaker_id_passed = False
        for call in mock_tts_instance.generate_audio.call_args_list:
            args, kwargs = call
            print(f"Called with: args={args}, kwargs={kwargs}")
            
            # Check if speaker_id=3 was passed
            if kwargs.get('speaker_id') == 3:
                speaker_id_passed = True
            
        self.assertTrue(speaker_id_passed, "Failed: speaker_id=3 was NOT passed to TTS!")
        print("SUCCESS: speaker_id=3 was passed correctly.")

if __name__ == '__main__':
    unittest.main()
