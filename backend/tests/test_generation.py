from app.models import ChatMessage
from app.rag.generation import build_context, build_messages


def _results():
    return [
        {"index": 1, "filename": "a.pdf", "page": 3, "text": "Alpha content."},
        {"index": 2, "filename": "b.txt", "page": None, "text": "Beta content."},
    ]


def test_build_context_labels_and_locations():
    ctx = build_context(_results())
    assert "[1] (a.pdf, p.3)" in ctx
    assert "[2] (b.txt)" in ctx
    assert "Alpha content." in ctx


def test_build_messages_appends_question_last_as_user():
    messages = build_messages([], "CTX", "What is alpha?", max_history=6)
    assert messages[-1]["role"] == "user"
    assert "QUESTION: What is alpha?" in messages[-1]["content"]
    assert "CONTEXT:" in messages[-1]["content"]


def test_build_messages_drops_leading_assistant_turns():
    history = [
        ChatMessage(role="assistant", content="stale"),
        ChatMessage(role="user", content="earlier question"),
        ChatMessage(role="assistant", content="earlier answer"),
    ]
    messages = build_messages(history, "CTX", "next?", max_history=6)
    # First message must be a user turn (Anthropic API requirement).
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "earlier question"


def test_build_messages_respects_history_limit():
    history = [ChatMessage(role="user", content=f"q{i}") for i in range(20)]
    messages = build_messages(history, "CTX", "final?", max_history=4)
    # 4 history + 1 current question.
    assert len(messages) == 5
