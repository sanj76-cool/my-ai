import streamlit as st

st.set_page_config(
    page_title="My AI",
    page_icon="🤖",
    layout="centered"
)

if "messages" not in st.session_state:
    st.session_state.messages = []

def get_response(message):
    message = message.lower().strip()

    if message in ["hi", "hello", "hey"]:
        return "Hello! Welcome to My AI. How can I help?"

    elif "your name" in message:
        return "I am My AI, your personal assistant!"

    elif "how are you" in message:
        return "I am doing great! Ready to help you."

    elif "python" in message:
        return "Python is a programming language used to build software, automation and AI."

    elif "help" in message:
        return "You can ask me about Python, AI, programming and more!"

    else:
        return "I am still learning. More intelligence is coming soon!"

st.title("🤖 My AI")
st.caption("Your personal AI assistant")

if st.button("🗑️ Clear conversation"):
    st.session_state.messages = []
    st.rerun()

st.divider()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

user_input = st.chat_input("Message My AI...")

if user_input:
    st.session_state.messages.append({
        "role": "user",
        "content": user_input
    })

    response = get_response(user_input)

    st.session_state.messages.append({
        "role": "assistant",
        "content": response
    })

    st.rerun()



