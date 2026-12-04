import unittest

from dialogue.generator import build_offline_reply, build_prompt
from voice.synthesizer import is_tts_available


class TestDialogueRemindersAndVoiceSafety(unittest.TestCase):
    def test_build_prompt_includes_reminders_when_provided(self):
        prompt = build_prompt(
            "What should I do now?",
            "confused",
            memories=["My daughter Priya visits on Sunday."],
            reminders=["DUE NOW (medicine, 08:00): Morning BP tablet"],
        )
        self.assertIn("Morning BP tablet", prompt)
        self.assertIn("My daughter Priya visits on Sunday.", prompt)

    def test_offline_reply_mentions_due_medicine_reminder(self):
        reply = build_offline_reply(
            "What medicine do I need to take?",
            "confused",
            memories=["My friend is named Ravi."],
            reminders=["DUE NOW (medicine, 08:00): Morning BP tablet — Take with water"],
        )
        self.assertIn("Morning BP tablet", reply)

    def test_is_tts_available_returns_bool_without_crashing(self):
        self.assertIsInstance(is_tts_available(), bool)


if __name__ == "__main__":
    unittest.main()
