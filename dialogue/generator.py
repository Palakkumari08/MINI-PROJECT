
def build_prompt(text, emotion, memories=None, reminders=None):
    """Build a supportive response prompt for Clara."""

    memories = memories or []
    reminders = reminders or []

    if memories:
        memory_context = "\n".join(
            f"- {memory}" for memory in memories
        )
    else:
        memory_context = "No relevant memories available."

    if reminders:
        reminder_lines = "\n".join(
            f"- {reminder}" for reminder in reminders
        )
        reminder_section = (
            f"\n\nActive medicine and daily routine reminders:\n{reminder_lines}"
        )
        reminder_instruction = (
            "\n- If relevant or due now, gently remind the user about their "
            "medicine or daily routine without sounding demanding."
        )
    else:
        reminder_section = ""
        reminder_instruction = ""

    prompt = f"""
You are Clara, a gentle AI companion for people living with dementia.

User's message: {text}
Detected emotion: {emotion}

Relevant personal memories:
{memory_context}{reminder_section}

Instructions:
- Be kind, patient, calm, and reassuring.
- Use simple language and short sentences.
- Respond naturally to the user's message and emotion.
- Never argue with, shame, or frighten the user.
- Never invent personal memories or claim certainty about unknown facts.
- Do not diagnose medical conditions.
- If the user seems distressed, respond gently.{reminder_instruction}
- Write a short, supportive reply.

Clara's reply:
""".strip()

    return prompt


def generate_reply(text, emotion, memories=None, reminders=None):
    """Generate clara's reply using gemini"""
    try:
        from google import genai

        client = genai.Client()

        prompt = build_prompt(text, emotion, memories, reminders=reminders)

        response = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=prompt,
        )

        if response.text:
            return response.text.strip()

    except Exception:
        pass

    return (
        "I'm here with you. "
        "Let's take a moment and try again."
    )


def build_offline_reply(text, emotion, memories=None, reminders=None):
    """Build a gentle, memory- and reminder-aware reply when Gemini is unavailable."""
    memories = memories or []
    reminders = reminders or []
    lowered = text.lower()

    emotion_openers = {
        "sad": "I hear that you are feeling a little low, and I am right here with you.",
        "anxious": "You are safe. Take a slow breath, and let us take things one step at a time.",
        "confused": "It is completely okay to feel unsure. I am here to help gently.",
        "lonely": "You are not alone right now. I am right here to keep you company.",
        "frustrated": "I understand this feels frustrating. We can take a calm moment together.",
        "happy": "It is lovely to hear from you! I am glad you are feeling good.",
        "calm": "I am right here with you.",
    }
    parts = [emotion_openers.get(emotion, "I am right here with you.")]

    personal_facts = [
        m for m in memories if not m.startswith("Recent ")
    ]
    if personal_facts and any(
        word in lowered
        for word in ("who", "family", "friend", "remember", "like", "song", "tea", "name")
    ):
        parts.append(f"From what you shared with me: {personal_facts[0]}")

    due_reminders = [r for r in reminders if r.startswith("DUE NOW")]
    upcoming_reminders = [r for r in reminders if r.startswith("UPCOMING SOON")]

    if any(
        word in lowered
        for word in ("medicine", "tablet", "pill", "routine", "schedule", "remind", "today")
    ):
        if due_reminders:
            parts.append(f"Gentle reminder — {due_reminders[0].replace('DUE NOW ', '')}.")
        elif upcoming_reminders:
            parts.append(
                f"Coming up soon — {upcoming_reminders[0].replace('UPCOMING SOON ', '')}."
            )
        else:
            parts.append("All of your scheduled reminders for right now look clear.")
    elif due_reminders:
        parts.append(
            f"Also, a gentle reminder: {due_reminders[0].replace('DUE NOW ', '')}."
        )

    return " ".join(parts)

