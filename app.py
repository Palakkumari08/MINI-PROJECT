"""Streamlit interface for Clara — Emotion-Aware AI Companion for Dementia Care."""

from __future__ import annotations

from datetime import datetime, time as dt_time
import importlib.util
import os
from pathlib import Path

import streamlit as st

from dialogue.generator import build_offline_reply, generate_reply
from emotion.detector import detect_emotion
from memory.store import MemoryStore
from reminders.manager import ReminderManager
from voice.synthesizer import generate_speech, is_tts_available


CATEGORY_ICONS = {
    "medicine": "💊",
    "routine": "☀️",
    "appointment": "📅",
}
EMOTION_OPTIONS = [
    "Auto-detect",
    "calm",
    "happy",
    "sad",
    "anxious",
    "confused",
    "lonely",
    "frustrated",
]
MEMORY_CATEGORIES = ["family", "preference", "comfort", "routine", "general"]
REFERENCE_AUDIO_PATH = Path("data/consented_reference.wav")
OUTPUT_AUDIO_PATH = Path("data/clara_latest_reply.wav")


def is_gemini_ready() -> bool:
    """Return True when GEMINI_API_KEY is set and google-genai is installed."""
    has_key = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    has_pkg = importlib.util.find_spec("google.genai") is not None
    return has_key and has_pkg


def get_stores() -> tuple[MemoryStore, ReminderManager]:
    """Initialize or return persistent MemoryStore and ReminderManager."""
    if "memory_store" not in st.session_state:
        st.session_state.memory_store = MemoryStore()
    if "reminder_manager" not in st.session_state:
        st.session_state.reminder_manager = ReminderManager()
    return st.session_state.memory_store, st.session_state.reminder_manager


def respond_to_user(
    user_text: str,
    memory_store: MemoryStore,
    reminder_manager: ReminderManager,
    emotion_override: str,
    voice_enabled: bool,
    voice_consent: bool,
    voice_language: str,
) -> None:
    """Detect emotion, gather memory & reminder context, generate and save reply."""
    detected = (
        detect_emotion(user_text)
        if emotion_override == "Auto-detect"
        else emotion_override
    )
    now = datetime.now()
    relevant_memories = memory_store.get_relevant_memories(user_text)
    reminder_cues = reminder_manager.format_for_prompt(now=now)

    memory_store.add_turn("user", user_text, emotion=detected)

    if is_gemini_ready():
        reply = generate_reply(
            user_text,
            detected,
            memories=relevant_memories,
            reminders=reminder_cues,
        )
    else:
        reply = build_offline_reply(
            user_text,
            detected,
            memories=relevant_memories,
            reminders=reminder_cues,
        )

    memory_store.add_turn("assistant", reply, emotion="calm")

    if (
        voice_enabled
        and voice_consent
        and REFERENCE_AUDIO_PATH.exists()
        and is_tts_available()
    ):
        try:
            OUTPUT_AUDIO_PATH.parent.mkdir(parents=True, exist_ok=True)
            generate_speech(
                text=reply,
                reference_audio=str(REFERENCE_AUDIO_PATH),
                output_audio=str(OUTPUT_AUDIO_PATH),
                language=voice_language,
            )
            st.session_state.latest_audio = str(OUTPUT_AUDIO_PATH)
        except Exception as exc:
            st.session_state.voice_error = f"Voice synthesis unavailable: {exc}"


def render_due_reminders_banner(reminder_manager: ReminderManager) -> None:
    """Display due and upcoming medicine/routine reminders prominently."""
    now = datetime.now()
    due, upcoming = reminder_manager.get_due_and_upcoming(now=now, upcoming_minutes=60)

    if not due and not upcoming:
        return

    st.subheader("Today's Gentle Reminders")
    for reminder in due:
        icon = CATEGORY_ICONS.get(reminder.category, "🔔")
        with st.container(border=True):
            col1, col2, col3 = st.columns([4, 1.2, 1.2])
            with col1:
                st.markdown(
                    f"**{icon} Due Now ({reminder.time_str}) — {reminder.title}**"
                )
                if reminder.notes:
                    st.caption(reminder.notes)
            with col2:
                if st.button("✓ Done", key=f"banner_done_{reminder.id}", use_container_width=True):
                    reminder_manager.mark_done(reminder.id, now=now)
                    st.rerun()
            with col3:
                if st.button("⏰ +15m", key=f"banner_snooze_{reminder.id}", use_container_width=True):
                    reminder_manager.snooze(reminder.id, minutes=15, now=now)
                    st.rerun()

    for reminder in upcoming:
        icon = CATEGORY_ICONS.get(reminder.category, "🔔")
        st.info(
            f"{icon} **Upcoming at {reminder.time_str}:** {reminder.title}"
            + (f" — {reminder.notes}" if reminder.notes else "")
        )


def render_companion_tab(
    memory_store: MemoryStore,
    reminder_manager: ReminderManager,
    emotion_override: str,
    voice_enabled: bool,
    voice_consent: bool,
    voice_language: str,
) -> None:
    """Render the main dementia-friendly companion chat and reminder banner."""
    render_due_reminders_banner(reminder_manager)

    st.subheader("Talk with Clara")
    st.caption(
        "Tap a quick prompt or type a message below. Clara remembers your personal "
        "context and gentle daily routine."
    )

    quick_cols = st.columns(4)
    quick_prompts = [
        ("💊 Medicine check", "What medicine do I need to take right now?"),
        ("☀️ Daily routine", "What is my routine for today?"),
        ("💛 Feeling lonely", "I am feeling a little lonely today."),
        ("👨‍👩‍👧 Family memory", "Tell me something nice about my family or friends."),
    ]
    for col, (label, prompt_text) in zip(quick_cols, quick_prompts):
        with col:
            if st.button(label, use_container_width=True):
                respond_to_user(
                    prompt_text,
                    memory_store,
                    reminder_manager,
                    emotion_override,
                    voice_enabled,
                    voice_consent,
                    voice_language,
                )
                st.rerun()

    if not memory_store.history:
        with st.chat_message("assistant"):
            st.write(
                "Hello, I am Clara. I am right here with you. "
                "How are you feeling right now?"
            )
    else:
        for turn in memory_store.history[-12:]:
            with st.chat_message(turn.role):
                st.write(turn.content)
                if turn.role == "user":
                    st.caption(f"Detected mood: {turn.emotion} • {turn.timestamp}")

    latest_audio = st.session_state.get("latest_audio")
    if latest_audio and Path(latest_audio).exists():
        st.audio(latest_audio, format="audio/wav")

    if st.session_state.get("voice_error"):
        st.warning(st.session_state.pop("voice_error"))

    user_input = st.chat_input("Type a message for Clara...")
    if user_input:
        respond_to_user(
            user_input,
            memory_store,
            reminder_manager,
            emotion_override,
            voice_enabled,
            voice_consent,
            voice_language,
        )
        st.rerun()


def render_reminders_tab(reminder_manager: ReminderManager) -> None:
    """Render caregiver controls for medicine and daily routine reminders."""
    st.subheader("Medicine & Daily Routine Schedule")
    st.caption(
        "Add medication times, meals, hydration breaks, walks, or appointments. "
        "Clara will gently remind the user when they are due."
    )

    col_seed, _ = st.columns([1.6, 3])
    with col_seed:
        if st.button("Load Sample Dementia Routine", use_container_width=True):
            added = reminder_manager.seed_sample_routine()
            if added:
                st.success(f"Added {added} sample medicine and routine reminders.")
                st.rerun()
            else:
                st.info("Reminders already exist. Delete or edit them below.")

    with st.form("add_reminder_form", clear_on_submit=True):
        c1, c2, c3 = st.columns([2.5, 1.2, 1.2])
        with c1:
            title = st.text_input(
                "Reminder Title",
                placeholder="e.g., Evening blood pressure tablet",
            )
        with c2:
            category = st.selectbox(
                "Category",
                options=["medicine", "routine", "appointment"],
                format_func=lambda c: f"{CATEGORY_ICONS[c]} {c.title()}",
            )
        with c3:
            selected_time = st.time_input(
                "Time",
                value=dt_time(8, 0),
                step=300,
            )

        notes = st.text_input(
            "Gentle Instructions (optional)",
            placeholder="e.g., Take 1 tablet with warm water after breakfast",
        )
        repeat_daily = st.checkbox("Repeat every day", value=True)
        submitted = st.form_submit_button("Add Reminder", type="primary")
        if submitted:
            if not title.strip():
                st.error("Please enter a reminder title.")
            else:
                reminder_manager.add_reminder(
                    title=title,
                    time_str=selected_time.strftime("%H:%M"),
                    category=category,
                    notes=notes,
                    repeat_daily=repeat_daily,
                )
                st.success("Reminder saved.")
                st.rerun()

    now = datetime.now()
    if not reminder_manager.reminders:
        st.info("No reminders scheduled yet. Add one above or load the sample routine.")
        return

    for reminder in reminder_manager.reminders:
        status = reminder.status(now=now)
        icon = CATEGORY_ICONS.get(reminder.category, "🔔")
        badge = {
            "due": "🔴 Due now",
            "upcoming": "🟡 Upcoming soon",
            "completed": "🟢 Done today",
            "snoozed": "⏰ Snoozed",
            "later": "🕒 Scheduled",
            "disabled": "⚪ Paused",
        }.get(status, status)

        with st.container(border=True):
            cols = st.columns([3.5, 1.2, 1.0, 1.0, 0.8])
            with cols[0]:
                st.markdown(f"**{icon} {reminder.time_str} — {reminder.title}**")
                if reminder.notes:
                    st.caption(reminder.notes)
            with cols[1]:
                st.write(badge)
            with cols[2]:
                if status != "completed":
                    if st.button("Done", key=f"tab_done_{reminder.id}", use_container_width=True):
                        reminder_manager.mark_done(reminder.id, now=now)
                        st.rerun()
            with cols[3]:
                if status in ("due", "upcoming"):
                    if st.button("Snooze", key=f"tab_snooze_{reminder.id}", use_container_width=True):
                        reminder_manager.snooze(reminder.id, minutes=15, now=now)
                        st.rerun()
            with cols[4]:
                if st.button("🗑️", key=f"tab_del_{reminder.id}", help="Delete reminder"):
                    reminder_manager.delete_reminder(reminder.id)
                    st.rerun()


def render_memory_tab(memory_store: MemoryStore) -> None:
    """Render caregiver controls for personal and conversational memories."""
    st.subheader("Conversational & Personal Memory")
    st.caption(
        "Store consented personal facts (family names, favorite songs, comforting "
        "routines). All memories are stored locally in JSON on this device."
    )

    col_seed, col_clear_chat, col_clear_all = st.columns(3)
    with col_seed:
        if st.button("Load Sample Personal Memories", use_container_width=True):
            added = memory_store.seed_sample_memories()
            if added:
                st.success(f"Added {added} sample personal memories.")
                st.rerun()
            else:
                st.info("Personal memories already exist below.")
    with col_clear_chat:
        if st.button("Clear Chat History", use_container_width=True):
            memory_store.clear_history()
            st.success("Recent chat history cleared.")
            st.rerun()
    with col_clear_all:
        if st.button("Clear All Memories & Chat", use_container_width=True):
            memory_store.clear_all()
            st.success("All local memories and chat history cleared.")
            st.rerun()

    with st.form("add_memory_form", clear_on_submit=True):
        c1, c2 = st.columns([3.5, 1.5])
        with c1:
            content = st.text_input(
                "Personal Memory / Comforting Fact",
                placeholder="e.g., My granddaughter Ananya plays the sitar.",
            )
        with c2:
            category = st.selectbox("Category", options=MEMORY_CATEGORIES)

        if st.form_submit_button("Save Memory", type="primary"):
            if not content.strip():
                st.error("Please enter a memory to save.")
            else:
                memory_store.add_personal_memory(content, category=category)
                st.success("Memory saved locally.")
                st.rerun()

    if not memory_store.personal_memories:
        st.info("No personal memories saved yet.")
    else:
        st.markdown("**Saved Personal Memories**")
        for mem in memory_store.personal_memories:
            with st.container(border=True):
                c1, c2 = st.columns([5, 0.8])
                with c1:
                    st.markdown(f"**[{mem.category.title()}]** {mem.content}")
                with c2:
                    if st.button("🗑️", key=f"del_mem_{mem.id}", help="Remove memory"):
                        memory_store.remove_personal_memory(mem.id)
                        st.rerun()


def main() -> None:
    """Entry point for the Clara Streamlit application."""
    st.set_page_config(
        page_title="Clara — Dementia Care Companion",
        page_icon="🌼",
        layout="wide",
    )

    memory_store, reminder_manager = get_stores()

    with st.sidebar:
        st.title("🌼 Clara")
        st.caption("Emotion-Aware Companion for Dementia Care")

        st.warning(
            "**Care & Safety Notice:** Clara is a supportive companion only — "
            "not a doctor, diagnostic tool, or replacement for human caregivers."
        )

        st.divider()
        st.subheader("System Status")
        if is_gemini_ready():
            st.success("Gemini Dialogue: Live API connected")
        else:
            st.info(
                "Gemini Dialogue: Offline companion mode "
                "(set `GEMINI_API_KEY` and install `google-genai` for live AI replies)"
            )

        tts_ready = is_tts_available()
        if tts_ready:
            st.success("XTTS-v2 Voice: Available")
        else:
            st.info("XTTS-v2 Voice: Separate `.venv-xtts` environment (text mode active)")

        st.divider()
        st.subheader("Emotion & Voice Controls")
        emotion_override = st.selectbox(
            "Emotion Input",
            options=EMOTION_OPTIONS,
            index=0,
            help="Auto-detects emotion from the message, or pick one manually for testing.",
        )

        voice_consent = st.checkbox(
            "I confirm the reference voice belongs to a consenting caregiver or family member.",
            value=False,
        )
        voice_enabled = st.checkbox(
            "Enable personalized voice output (when XTTS-v2 is available)",
            value=False,
            disabled=not voice_consent,
        )
        voice_language = st.selectbox("Voice Language", options=["en", "hi"], index=1)

        if voice_consent:
            uploaded_wav = st.file_uploader(
                "Upload consented caregiver WAV reference",
                type=["wav"],
            )
            if uploaded_wav is not None:
                REFERENCE_AUDIO_PATH.parent.mkdir(parents=True, exist_ok=True)
                REFERENCE_AUDIO_PATH.write_bytes(uploaded_wav.getvalue())
                st.success("Reference voice saved locally.")

    st.title("Clara — Supportive Companion")
    tab_chat, tab_reminders, tab_memory = st.tabs(
        ["💬 Companion & Reminders", "💊 Medicine & Daily Routine", "🧠 Memory & Privacy"]
    )

    with tab_chat:
        render_companion_tab(
            memory_store=memory_store,
            reminder_manager=reminder_manager,
            emotion_override=emotion_override,
            voice_enabled=voice_enabled,
            voice_consent=voice_consent,
            voice_language=voice_language,
        )

    with tab_reminders:
        render_reminders_tab(reminder_manager)

    with tab_memory:
        render_memory_tab(memory_store)


if __name__ == "__main__":
    main()
