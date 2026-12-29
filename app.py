import ast
import json
import operator
import random
import re
import xml.etree.ElementTree as ET
import html
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from collections import Counter
from io import BytesIO

from docx import Document
from pypdf import PdfReader

import streamlit as st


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

GENERAL_KNOWLEDGE = [
    (
        ("capital of france", "france's capital"),
        "The capital of France is Paris.",
    ),
    (
        ("largest ocean",),
        "The Pacific Ocean is the largest ocean on Earth.",
    ),
    (
        ("red planet", "planet mars"),
        "Mars is often called the Red Planet because iron-rich dust makes its surface look reddish.",
    ),
    (
        ("photosynthesis",),
        "Photosynthesis is how plants use sunlight, water, and carbon dioxide to make food and release oxygen.",
    ),
    (
        ("how many planets", "planets in the solar system"),
        "There are eight planets in our Solar System.",
    ),
    (
        ("boiling point of water",),
        "At sea level, pure water boils at 100°C (212°F).",
    ),
    (
        ("what is gravity", "explain gravity"),
        "Gravity is the force that attracts objects with mass toward one another.",
    ),
]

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
            if abs(node.value) > 10**100:
                raise ValueError("That number is too large.")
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


def wikipedia_answer(question):
    headers = {"User-Agent": "StudyAI/1.0 (educational Streamlit app)"}
    search_url = "https://en.wikipedia.org/w/api.php?" + urlencode({
        "action": "query",
        "list": "search",
        "srsearch": question,
        "format": "json",
        "srlimit": 1,
    })

    try:
        request = Request(search_url, headers=headers)
        with urlopen(request, timeout=10) as response:
            search_data = json.loads(response.read().decode("utf-8"))

        pages = search_data.get("query", {}).get("search", [])
        if not pages:
            return "I couldn't find a matching Wikipedia article. Try rephrasing your question."

        title = pages[0].get("title")
        if not title:
            return "I couldn't find a matching Wikipedia article. Try rephrasing your question."

        summary_url = (
            "https://en.wikipedia.org/api/rest_v1/page/summary/"
            + quote(title.replace(" ", "_"), safe="")
        )
        request = Request(summary_url, headers=headers)

        with urlopen(request, timeout=10) as response:
            page = json.loads(response.read().decode("utf-8"))

        summary = page.get("extract")
        link = page.get("content_urls", {}).get("desktop", {}).get("page")

        if not summary:
            return "I found a Wikipedia page, but it doesn't have a summary."

        if link:
            return f"{summary}\n\nSource: [Wikipedia article]({link})"
        return summary

    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return "I couldn't reach Wikipedia just now. Check your internet connection and try again."


@st.cache_data(ttl=900)

def scholarly_answer(question):
    params = urlencode({
        "query.bibliographic": question,
        "rows": 3,
        "select": "title,author,published,URL,abstract",
    })
    request = Request(
        f"https://api.crossref.org/works?{params}",
        headers={"User-Agent": "StudyAI/1.0 (educational app)"},
    )

    try:
        with urlopen(request, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return "I couldn't reach the scholarly search service."

    papers = data.get("message", {}).get("items", [])
    if not papers:
        return "I couldn't find matching scholarly papers."

    results = []
    for paper in papers:
        title = (paper.get("title") or ["Untitled paper"])[0]
        authors = paper.get("author", [])
        author_names = [
            " ".join(
                part for part in (author.get("given"), author.get("family")) if part
            )
            for author in authors[:3]
        ]
        date_parts = paper.get("published", {}).get("date-parts", [[]])[0]
        year = date_parts[0] if date_parts else "Year unavailable"

        abstract = html.unescape(paper.get("abstract", ""))
        abstract = re.sub(r"<[^>]*>", " ", abstract)
        abstract = re.sub(r"\s+", " ", abstract).strip()

        results.append(f"**{title}** ({year})")
        if author_names:
            results.append(f"Authors: {', '.join(author_names)}")
        results.append(
            f"Abstract: {abstract[:800]}" if abstract else "Abstract not available."
        )
        if paper.get("URL"):
            results.append(f"Paper: {paper['URL']}")
        results.append("---")

    return "\n\n".join(results[:-1])

def get_bbc_headlines(feed_url):
    request = Request(
        feed_url,
        headers={"User-Agent": "StudyAI/1.0 (Streamlit app)"},
    )

    try:
        with urlopen(request, timeout=10) as response:
            xml_data = response.read()
    except (HTTPError, URLError, TimeoutError) as error:
        raise RuntimeError("Could not reach the BBC news feed.") from error

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as error:
        raise RuntimeError("The BBC news feed returned unreadable data.") from error

    headlines = []
    for item in root.findall("./channel/item")[:10]:
        title = item.findtext("title")
        link = item.findtext("link")
        if title and link:
            headlines.append({"title": title, "link": link})

    return headlines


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
            "Try asking a general-knowledge question, or use:\n"
            "• `Calculate 10 * (5 + 2)`\n"
            "• `Quiz me`, then `Show answer`\n"
            "• `Give me a study tip`\n"
            "• Add your own flashcards in the sidebar"
        )

    for phrases, answer in GENERAL_KNOWLEDGE:
        if any(phrase in lower for phrase in phrases):
            return answer

    scholar_result = scholarly_answer(message)
    wikipedia_result = wikipedia_answer(message)

    return (
        f"**Scholarly papers**\n\n{scholar_result}"
        f"\n\n---\n\n**Wikipedia**\n\n{wikipedia_result}"
    ) 

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by",
    "for", "from", "had", "has", "have", "he", "her", "his", "in",
    "is", "it", "its", "of", "on", "or", "that", "the", "their",
    "this", "to", "was", "were", "will", "with",
}


def extract_document_text(uploaded_file):
    file_name = uploaded_file.name.lower()
    file_bytes = uploaded_file.getvalue()

    if file_name.endswith(".txt"):
        text = file_bytes.decode("utf-8-sig")
    elif file_name.endswith(".pdf"):
        reader = PdfReader(BytesIO(file_bytes))
        if reader.is_encrypted:
            raise ValueError("This PDF is password-protected.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif file_name.endswith(".docx"):
        document = Document(BytesIO(file_bytes))
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        tables = [
            " ".join(cell.text for cell in row.cells)
            for table in document.tables
            for row in table.rows
        ]
        text = "\n".join(paragraphs + tables)
    else:
        raise ValueError("Choose a PDF, DOCX, or TXT file.")

    if not text.strip():
        raise ValueError(
            "No readable text was found. Scanned PDFs need OCR before "
            "they can be summarized."
        )

    return text


def summarize_document(text, maximum_sentences=5):
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text)
        if sentence.strip()
    ]
    if not sentences:
        return []

    words = [
        word.lower()
        for word in re.findall(r"\b[\w'-]+\b", text)
        if word.lower() not in STOP_WORDS and len(word) > 2
    ]
    frequencies = Counter(words)

    if not frequencies:
        return sentences[:maximum_sentences]

    scored_sentences = []
    for index, sentence in enumerate(sentences):
        sentence_words = [
            word.lower()
            for word in re.findall(r"\b[\w'-]+\b", sentence)
            if word.lower() not in STOP_WORDS and len(word) > 2
        ]
        score = sum(frequencies[word] for word in sentence_words)
        scored_sentences.append((score, index, sentence))

    selected = sorted(
        scored_sentences,
        key=lambda item: (-item[0], item[1]),
    )[:maximum_sentences]

    return [
        sentence
        for _, _, sentence in sorted(selected, key=lambda item: item[1])
    ]


st.title("🤖 Study AI")
st.caption("Ask questions, calculate, and quiz yourself")

st.subheader("📄 Document overview")
uploaded_document = st.file_uploader(
    "Upload a PDF, DOCX, or TXT file (up to 10 MB)",
    type=["pdf", "docx", "txt"],
)

if uploaded_document:
    if uploaded_document.size > 10 * 1024 * 1024:
        st.error("The file is larger than 10 MB.")
    else:
        try:
            document_text = extract_document_text(uploaded_document)
            overview = summarize_document(document_text)

            st.caption(
                f"{uploaded_document.name} · "
                f"{len(document_text.split())} words"
            )
            st.markdown("**Key points**")
            for sentence in overview:
                st.write(f"- {sentence}")

        except (UnicodeDecodeError, ValueError) as error:
            st.error(f"Could not read this document: {error}")

st.divider()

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


st.markdown(
    """
    <style>
    .chat-scroll-latest {
        position: fixed;
        right: 1.5rem;
        bottom: 5.5rem;
        z-index: 1000;
        display: inline-flex;
        width: 3rem;
        height: 3rem;
        align-items: center;
        justify-content: center;
        border: 1px solid rgba(128, 128, 128, 0.4);
        border-radius: 50%;
        background: var(--secondary-background-color);
        color: var(--text-color);
        font-size: 1.5rem;
        text-decoration: none;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18);
    }
    </style>
    <a class="chat-scroll-latest"
       href="#latest-chat-message"
       title="Go to latest message">↓</a>
    """,
    unsafe_allow_html=True,
)

for chat_message in st.session_state.messages:
    if chat_message["role"] == "user":
        left_space, right_message = st.columns([1, 3])
        with right_message:
            st.chat_message("user", avatar="🧑").write(
                chat_message["content"]
            )
    else:
        left_message, right_space = st.columns([3, 1])
        with left_message:
            st.chat_message("assistant", avatar="🤖").write(
                chat_message["content"]
            )

st.markdown(
    '<div id="latest-chat-message"></div>',
    unsafe_allow_html=True,
)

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
