"""Conversational memory management for Clara.

Stores consented personal/family memories and recent conversation turns locally
in JSON so Clara can maintain warm, continuous context without relying on
external databases.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
import json
from pathlib import Path
import re
from typing import Iterable
from uuid import uuid4


DEFAULT_MEMORY_PATH = Path("data/clara_memory.json")
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do",
    "for", "from", "had", "has", "have", "he", "her", "here", "him", "his",
    "how", "i", "if", "in", "is", "it", "its", "me", "my", "no", "not",
    "of", "on", "or", "our", "she", "so", "that", "the", "their", "them",
    "then", "there", "these", "they", "this", "to", "us", "was", "we",
    "were", "what", "when", "where", "which", "who", "will", "with", "you",
    "your",
}


def _tokenize(text: str) -> set[str]:
    """Extract lowercase alphanumeric word tokens excluding common stopwords."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if len(t) > 1 and t not in _STOPWORDS}


@dataclass
class ConversationTurn:
    """Single message turn in the conversation history."""

    role: str
    content: str
    emotion: str = "calm"
    timestamp: str = ""

    def __post_init__(self) -> None:
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat(timespec="seconds")


@dataclass
class PersonalMemory:
    """A consented personal fact or comforting memory for the user."""

    id: str
    content: str
    category: str = "general"
    created_at: str = ""

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = datetime.now().isoformat(timespec="seconds")


class MemoryStore:
    """Local JSON-backed store for personal facts and conversational history."""

    def __init__(
        self,
        storage_path: str | Path = DEFAULT_MEMORY_PATH,
        max_history: int = 30,
    ) -> None:
        self.storage_path = Path(storage_path)
        self.max_history = max_history
        self.personal_memories: list[PersonalMemory] = []
        self.history: list[ConversationTurn] = []
        self.load()

    def load(self) -> None:
        """Load stored memories and chat history from disk if present."""
        if not self.storage_path.exists():
            self.personal_memories = []
            self.history = []
            return

        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self.personal_memories = []
            self.history = []
            return

        self.personal_memories = [
            PersonalMemory(**item)
            for item in raw.get("personal_memories", [])
            if isinstance(item, dict) and item.get("content")
        ]
        self.history = [
            ConversationTurn(**item)
            for item in raw.get("history", [])
            if isinstance(item, dict) and item.get("content")
        ][-self.max_history :]

    def save(self) -> None:
        """Persist current personal memories and conversation history to disk."""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "personal_memories": [asdict(m) for m in self.personal_memories],
            "history": [asdict(t) for t in self.history[-self.max_history :]],
        }
        self.storage_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def add_personal_memory(
        self,
        content: str,
        category: str = "general",
    ) -> PersonalMemory:
        """Add a consented personal memory if non-empty and not duplicated."""
        cleaned = " ".join(content.strip().split())
        if not cleaned:
            raise ValueError("Memory content cannot be empty.")

        for existing in self.personal_memories:
            if existing.content.lower() == cleaned.lower():
                return existing

        memory = PersonalMemory(
            id=uuid4().hex[:8],
            content=cleaned,
            category=category.strip().lower() or "general",
        )
        self.personal_memories.append(memory)
        self.save()
        return memory

    def remove_personal_memory(self, memory_id: str) -> bool:
        """Remove a personal memory by id. Returns True if removed."""
        before = len(self.personal_memories)
        self.personal_memories = [
            m for m in self.personal_memories if m.id != memory_id
        ]
        changed = len(self.personal_memories) != before
        if changed:
            self.save()
        return changed

    def add_turn(
        self,
        role: str,
        content: str,
        emotion: str = "calm",
    ) -> ConversationTurn:
        """Record a user or assistant turn in recent conversation history."""
        cleaned = content.strip()
        if not cleaned:
            raise ValueError("Conversation turn content cannot be empty.")

        turn = ConversationTurn(
            role=role,
            content=cleaned,
            emotion=emotion or "calm",
        )
        self.history.append(turn)
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history :]
        self.save()
        return turn

    def clear_history(self) -> None:
        """Clear recent conversation turns while keeping personal memories."""
        self.history = []
        self.save()

    def clear_all(self) -> None:
        """Clear both personal memories and conversation history."""
        self.personal_memories = []
        self.history = []
        self.save()

    def get_relevant_memories(
        self,
        query: str,
        limit: int = 5,
        recent_turns: int = 4,
    ) -> list[str]:
        """Return personal memories and recent context relevant to the query.

        Scores personal memories by token overlap with the query and appends
        recent conversation turns so Clara remembers immediate context.
        """
        query_tokens = _tokenize(query)
        scored: list[tuple[int, int, PersonalMemory]] = []

        for idx, mem in enumerate(self.personal_memories):
            mem_tokens = _tokenize(mem.content)
            overlap = len(query_tokens & mem_tokens)
            scored.append((overlap, idx, mem))

        # Prioritize matching memories; if none match, include most recent ones
        # so Clara still knows key personal facts (e.g. family/caregiver).
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        selected_personal = [
            item[2].content for item in scored[:limit]
        ]

        recent_context = [
            f"Recent {turn.role} message: {turn.content}"
            for turn in self.history[-recent_turns:]
        ]

        return selected_personal + recent_context

    def seed_sample_memories(self, samples: Iterable[tuple[str, str]] | None = None) -> int:
        """Populate starter personal memories for demos if none exist."""
        if self.personal_memories:
            return 0

        defaults = samples or [
            ("My daughter Priya visits every Sunday afternoon.", "family"),
            ("My best friend's name is Ravi.", "family"),
            ("Listening to old Kishore Kumar songs helps me feel relaxed.", "comfort"),
            ("I enjoy drinking warm herbal tea after my evening walk.", "preference"),
        ]
        count = 0
        for text, category in defaults:
            self.add_personal_memory(text, category=category)
            count += 1
        return count
