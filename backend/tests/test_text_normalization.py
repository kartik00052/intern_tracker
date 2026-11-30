from app.utils.text_normalization import (
    normalize_skill,
    normalize_text,
    normalize_title,
)


def test_normalize_text_repairs_unicode_and_whitespace() -> None:
    assert (
        normalize_title("Software Engineer â€“ Intern  ")
        == "Software Engineer – Intern"
    )
    assert normalize_text("  hello\u200b world  ") == "hello world"


def test_normalize_skill_preserves_technical_tokens() -> None:
    assert normalize_skill(" C++ ,") == "C++"
    assert normalize_skill("C#") == "C#"
    assert normalize_skill(" Node.js ") == "Node.js"
    assert normalize_skill(".NET") == ".NET"
