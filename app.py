import ast
import operator
import random
import re
import streamlit as st

st.set_page_config(
    page_title="Study AI",
    page_icon="🤖",
    layout="centered"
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
        raise ValueError("Expression too long")

    def solve(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value

        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            left = solve(node.left)
            right = solve(node.right)

            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("Power too large")

            result = OPERATORS[type(node.op)](left, right)

            if abs(result) > 10**100:
                raise ValueError("Answer too large")

            return result

        if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](solve(node.operand))

        raise ValueError("Invalid expression")

    tree = ast.parse(expression, mode="eval")
    return solve(tree.body)


def extract_math(message):
    original = message.strip()

    for prefix in ("math ", "calculate ", "solve "):
        if original.lower().startswith(prefix):
            return original[len(prefix):].strip()

    if re.fullmatch(r"[\d\s+\-*/().%]+", original):
        if any(character.isdigit() for character in original):
            if any(character in "+-*/%" for character in original):
                return original

    return None


def get_response(message):
    original = message.strip()
    lower = original.lower()

    math_expression = extract_math(original)
    if math_expression:
        try:
            answer = calculate(math_expression)
            return f"🧮 Calculation:\n\n**{math_expression} = {answer}**"
        except ZeroDivisionError:
            return "You cannot divide a number by zero."
        except (ValueError, SyntaxError, TypeError, OverflowError):
            return "I couldn't calculate that. Please enter a valid expression."

    if lower in ("hi", "hello", "hey"):
        return "Hello! I can chat, solve maths, create flashcards, and run quizzes."

    if "your name" in lower:
        return "I am Study AI, your study assistant!"

    if "how are you" in lower:
        return "I'm ready to help you study!"

    if "python" in lower:
        return "Python is a programming language used for software, automation, data science, and AI."

    if "quiz" in lower or "test me" in lower:
        if not st.session_state.flashcards:
            return "Add a flashcard first, then ask me to start a quiz."

        card = random.choice(st.session_state.flashcards)
        st.session_state["quiz_answer"] = card["answer"]
        return f"📝 Quiz: **{card['question']}**"

    if "flashcard" in lower or "card" in lower:
        count = len(st.session_state.flashcards)
        return f"You have {count} flashcard(s). Add or manage them in the sidebar."

    if "hint" in lower:
        answer = st.session_state.get("quiz_answer")
        if not answer:
            return "Start a quiz with 'quiz me' first."
        return f"Hint: it starts with '{answer[0]}'."

    if lower in ("answer", "show answer"):
        answer = st.session_state.get("quiz_answer")
        if not answer:
            return "Start a quiz with 'quiz me' first."
        st.session_state.pop("quiz_answer", None)
        return f"The answer is: **{answer}**"

    if "study tip" in lower:
        tips = [
            "Study in 25-minute sessions, then take a 5-minute break.",
            "Explain the topic in your own words.",
            "Test yourself instead of only rereading notes.",
            "Review difficult cards more often.",
        ]
        return random.choice(tips)

    if lower == "help":
        return (
            "Try:\n"
            "• `Calculate 10 * (5 + 2)`\n"
            "• `Quiz me`\n"
            "• `Show answer`\n"
            "• `Give me a study tip`\n"
            "• `Python`\n"
            "• Add flashcards from the sidebar"
        )

    return (
        "I don't know that yet, but I can help with maths, flashcards, "
        "quizzes, Python, and study tips. Type `help` to see options."
    )


st.title("🤖 Study AI")
st.caption("Chat, calculate, learn, and quiz yourself")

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
            st.warning("Enter both a question and answer.")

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