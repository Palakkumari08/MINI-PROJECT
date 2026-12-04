
import streamlit as st

# Page configuration
st.set_page_config(
    page_title="Clara - AI Companion",
    page_icon="❤️",
    layout="centered"
)

# Clara heading
st.title("❤️ Clara")
st.subheader("Your caring AI companion")

st.write(
    "Hello! I'm Clara. "
    "I'm happy to talk with you today."
)

st.divider()

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display previous messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])

# User input
user_message = st.chat_input("Type your message here...")

if user_message:
    # Save user message
    st.session_state.messages.append({
        "role": "user",
        "content": user_message
    })

    with st.chat_message("user"):
        st.write(user_message)

    # Temporary response
    response = (
        "I'm happy to hear from you! "
        "I'm here to listen. ❤️"
    )

    st.session_state.messages.append({
        "role": "assistant",
        "content": response
    })

    with st.chat_message("assistant"):
        st.write(response)
