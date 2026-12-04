import tempfile
import unittest
from pathlib import Path

from memory.store import MemoryStore


class TestMemoryStore(unittest.TestCase):
    def test_add_dedup_and_persist_personal_memories(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.json"
            store = MemoryStore(storage_path=path)

            m1 = store.add_personal_memory("My friend is named Ravi.", category="family")
            m2 = store.add_personal_memory("my friend is named ravi.", category="family")
            self.assertEqual(m1.id, m2.id)
            self.assertEqual(len(store.personal_memories), 1)

            reloaded = MemoryStore(storage_path=path)
            self.assertEqual(len(reloaded.personal_memories), 1)
            self.assertEqual(reloaded.personal_memories[0].content, "My friend is named Ravi.")

    def test_relevant_memory_retrieval_prioritizes_matches_and_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = MemoryStore(storage_path=Path(tmp) / "memory.json")
            store.add_personal_memory("I enjoy warm herbal tea in the evening.", category="preference")
            store.add_personal_memory("My daughter Priya visits on Sunday.", category="family")
            store.add_turn("user", "Hello Clara", emotion="calm")
            store.add_turn("assistant", "Hello! I am right here with you.", emotion="calm")

            results = store.get_relevant_memories("When does Priya visit?", limit=1, recent_turns=2)
            self.assertIn("My daughter Priya visits on Sunday.", results)
            self.assertTrue(any("Recent user message: Hello Clara" in r for r in results))

    def test_remove_and_clear_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = MemoryStore(storage_path=Path(tmp) / "memory.json")
            mem = store.add_personal_memory("I like classical music.")
            store.add_turn("user", "Play a song", emotion="happy")

            self.assertTrue(store.remove_personal_memory(mem.id))
            self.assertFalse(store.remove_personal_memory("nonexistent"))
            self.assertEqual(len(store.personal_memories), 0)

            store.clear_history()
            self.assertEqual(len(store.history), 0)

            store.seed_sample_memories()
            self.assertGreater(len(store.personal_memories), 0)
            store.clear_all()
            self.assertEqual(len(store.personal_memories), 0)


if __name__ == "__main__":
    unittest.main()
