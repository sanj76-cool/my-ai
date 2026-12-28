import streamlit as st
import ast
import operator

st.set_page_config(
    page_title="My AI",
    page_icon="🤖",
    layout="centered"
)

# -----------------------------
# SAFE MATHS CALCULATOR
# -----------------------------

operators = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos
}

def calculate(expression):
    if len(expression) > 100:
        raise ValueError("That calculation is too long.")

    def solve(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value

        if isinstance(node, ast.BinOp) and type(node.op) in operators:
            left = solve(node.left)
            right = solve(node.right)

            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("That power is too large.")

            result = operators[type(node.op)](left, right)

            if abs(result) > 10**100:
                raise ValueError("The answer is too large.")

            return result

        if isinstance(node, ast.UnaryOp) and type(node.op) in operators:
            return operators[type(node.op)](solve(node.operand))

        raise ValueError("Please enter a valid maths expression.")

    tree = ast.parse(expression, mode="eval")
    return solve(tree.body)


def get_response(message):
    original_message = message.strip()
    message = original_message.lower().strip()

    # Maths feature
    math_expression = None

    for prefix in ["math ", "calculate ", "solve "]:
        if message.startswith(prefix):
            math_expression = original_message[len(prefix):].strip()
            break

    # Also recognize simple arithmetic expressions
    if math_expression is None:
        allowed_chars = set("0123456789+-*/().% ")
        if (
            message
            and any(char.isdigit() for char in message)
            and any(char in "+-*/%" for char in message)
            and all(char in allowed_chars for char in message)
        ):
            math_expression = message

    if math_expression:
        try:
            answer = calculate(math_expression)
            return f"🧮 Calculation:\n\n{math_expression} = **{answer}**"
        except ZeroDivisionError:
            return "You cannot divide a number by zero!"
        except (ValueError, SyntaxError, TypeError, OverflowError):
            return "I couldn't solve that. Please enter a valid maths expression."

    # Normal conversation stays available
    if message in ["hi", "hello", "hey"]:
        return "Hello! Welcome to My AI. How can I help?"

    elif "your name" in message:
        return "I am My AI, your personal assistant!"

    elif "how are you" in message:
        return "I am doing great! Ready to help you."

    elif "python" in message:
        return "Python is a programming language used to build software, automation and AI."

    elif "help" in message:
        return (
            "You can ask me about:\n"
            "• Normal conversation\n"
            "• Maths calculations\n"
            "• Python\n"
            "• Programming and AI"
        )

    else:
        return (
            "I am still learning! I can chat using my built-in "
            "responses and solve maths calculations. More intelligence "
            "is coming soon!"
        )


# -----------------------------
# CHAT APPLICATION
# -----------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []

st.title("🤖 My AI")
st.caption("Your personal AI assistant")

if st.button("🗑️ Clear conversation"):
    st.session_state.messages = []
    st.rerun()

st.divider()

# Display previous messages
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

# Chat input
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




