import ast
import operator
import os
import random
import re

import streamlit as st
from openai import OpenAI, OpenAIError

st.set_page_config(
    page_title="Study AI",
    page_icon="🤖",
    layout="centered",
)

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

if "messages" not in st.session_state:
    st.session_state.messages = []

if "flashcards" not in st.session_state:
    st.session_state.flashcards = [
        {"question": "What does CPU stand for?", "answer": "Central Processing Unit"},
        {"question": "What is 12 * 5?", "answer": "60"},
    ]


def calculate(expression):
    if len(expression) > 100:
        raise ValueError("That calculation is too long.")

    def solve(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value

        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            left = solve(node.left)
            right = solve(node.right)

            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("That power is too large.")

            result = OPERATORS[type(node.op)](left, right)

            if abs(result) > 10**100:
                raise ValueError("The answer is too large.")

            return result

        if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](solve(node.operand))

        raise ValueError("Please enter a valid maths expression.")

    tree = ast.parse(expression, mode="eval")
    return solve(tree.body)


def extract_math(message):
    original = message.strip()

    for prefix in ("math ", "calculate ", "solve "):
        if original.lower().startswith(prefix):
            return original[len(prefix):].strip()

    if re.fullmatch(r"[\d\s+\-*/().%]+", original):
        if any(char.isdigit() for char in original) and any(
            char in "+-*/%" for char in original
        ):
            return original

    return None


def ask_ai():
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return (
            "AI answers aren't set up yet. Set the OPENAI_API_KEY "
            "environment variable, then restart the app."
        )

    history = [
        {"role": msg["role"], "content": msg["content"]}
        for msg in st.session_state.messages[-12:]
    ]

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model="gpt-4.1-mini",
            instructions=(
                "You are a friendly study assistant. Answer general-knowledge "
                "questions clearly and accurately. Explain things simply, and "
                "say when you are uncertain."
            ),
            input=history,
        )
        return response.output_text.strip()
    except OpenAIError as error:
        return f"AI request failed: {error}"


def get_response(message):
    lower = message.strip().lower()

    math_expression = extract_math(message)
    if math_expression:
        try:
            answer = calculate(math_expression)
            return f"🧮 **{math_expression} = {answer}**"
        except ZeroDivisionError:
            return "You cannot divide a number by zero."
        except (ValueError, SyntaxError, TypeError, OverflowError):
            return "I couldn't solve that. Please enter a valid maths expression."

    if lower in ("hi", "hello", "hey"):
        return "Hello! I can answer questions, solve maths, and help you study."

    if "quiz" in lower or "test me" in lower:
        if not st.session_state.flashcards:
            return "Add a flashcard first, then ask me to start a quiz."

        card = random.choice(st.session_state.flashcards)
        st.session_state.quiz_answer = card["answer"]
        return f"📝 Quiz: **{card['question']}**\n\nType `show answer` when you're ready."

    if lower in ("show answer", "answer"):
        answer = st.session_state.get("quiz_answer")
        if not answer:
            return "Start a quiz first by typing `quiz me`."
        st.session_state.pop("quiz_answer", None)
        return f"The answer is: **{answer}**"

    if "hint" in lower:
        answer = st.session_state.get("quiz_answer")
        if not answer:
            return "Start a quiz first by typing `quiz me`."
        return f"Hint: the answer starts with **{answer[0]}**."

    if "study tip" in lower:
        return random.choice([
            "Study for 25 minutes, then take a 5-minute break.",
            "Try explaining the topic in your own words.",
            "Test yourself instead of only rereading your notes.",
            "Review difficult flashcards more often.",
        ])

    if lower == "help":
        return (
            "Try asking a general question, or use:\n"
            "• `Calculate 10 * (5 + 2)`\n"
            "• `Quiz me` and then `Show answer`\n"
            "• `Give me a study tip`\n"
            "• Add flashcards in the sidebar"
        )

    # Questions not handled above are sent to the AI model.
    return ask_ai()


st.title("🤖 Study AI")
st.caption("Ask questions, calculate, and quiz yourself")

with st.sidebar:
    st.header("📚 Flashcards")

    question = st.text_input("Question")
    answer = st.text_input("Answer")

    if st.button("Add flashcard"):
        if question.strip() and answer.strip():
            st.session_state.flashcards.append({
                "question": question.strip(),
                "answer": answer.strip(),
            })
            st.success("Flashcard added!")
            st.rerun()
        else:
            st.warning("Enter both a question and an answer.")

    st.divider()

    for index, card in enumerate(st.session_state.flashcards):
        st.markdown(f"**{index + 1}. {card['question']}**")
        st.caption(card["answer"])

        if st.button("Delete", key=f"delete_{index}"):
            st.session_state.flashcards.pop(index)
            st.rerun()

    st.divider()

    if st.button("Clear conversation"):
        st.session_state.messages = []
        st.session_state.pop("quiz_answer", None)
        st.rerun()


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])


user_input = st.chat_input("Ask Study AI...")

if user_input:
    st.session_state.messages.append({
        "role": "user",
        "content": user_input,
    })

    response = get_response(user_input)

    st.session_state.messages.append({
        "role": "assistant",
        "content": response,
    })

    st.rerun()