import unittest

from emotion.detector import detect_emotion


class TestEmotionDetector(unittest.TestCase):
    def test_detects_dementia_relevant_emotions(self):
        self.assertEqual(detect_emotion("I forgot where I put my keys and feel confused"), "confused")
        self.assertEqual(detect_emotion("I am feeling lonely today"), "lonely")
        self.assertEqual(detect_emotion("I feel scared and worried"), "anxious")
        self.assertEqual(detect_emotion("Thank you, I feel wonderful and happy"), "happy")
        self.assertEqual(detect_emotion("Hello Clara"), "calm")


if __name__ == "__main__":
    unittest.main()
