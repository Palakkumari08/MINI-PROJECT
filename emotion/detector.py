"""Lightweight text-based emotion recognition for Clara.

Provides a fast, zero-dependency fallback detector so Clara can adapt her tone
to common dementia-care emotional states (confused, anxious, sad, lonely,
frustrated, happy, calm) even without an external ML emotion model.
"""

from __future__ import annotations

import re


EMOTION_KEYWORDS: dict[str, tuple[str, ...]] = {
    "confused": (
        "confused", "forgot", "forget", "remember", "where am i", "who is",
        "what day", "what time", "lost", "don't know", "dont know",
        "mixed up", "why am i",
    ),
    "anxious": (
        "scared", "afraid", "worried", "worry", "anxious", "nervous",
        "panic", "frightened", "uneasy", "restless", "stressed", "help me",
    ),
    "lonely": (
        "lonely", "alone", "miss", "missed", "nobody", "no one", "isolated",
        "empty",
    ),
    "sad": (
        "sad", "unhappy", "cry", "crying", "tears", "upset", "down",
        "hurt", "tired", "heavy heart",
    ),
    "frustrated": (
        "angry", "mad", "frustrated", "annoyed", "irritated", "hate",
        "can't do", "cant do", "stupid",
    ),
    "happy": (
        "happy", "good", "great", "wonderful", "glad", "joy", "smile",
        "loved", "thank", "thanks", "better", "nice", "peaceful",
    ),
}


def detect_emotion(text: str) -> str:
    """Detect the primary emotional tone from the user's message.

    Defaults to 'calm' when no strong emotional cues are present.
    """
    cleaned = " ".join(text.lower().strip().split())
    if not cleaned:
        return "calm"

    scores: dict[str, int] = {}
    for emotion, keywords in EMOTION_KEYWORDS.items():
        score = 0
        for kw in keywords:
            if " " in kw:
                if kw in cleaned:
                    score += 2
            else:
                if re.search(rf"\b{re.escape(kw)}\b", cleaned):
                    score += 1
        if score > 0:
            scores[emotion] = score

    if not scores:
        return "calm"

    return max(scores, key=lambda name: scores[name])
