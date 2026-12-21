"""Job description cleaning and boilerplate removal preserving original text separately."""

import re

from bs4 import BeautifulSoup

_BOILERPLATE_PATTERNS = [
    re.compile(r"equal opportunity employer.*?(?:\n\n|\Z)", re.I | re.S),
    re.compile(r"we are an equal opportunity.*?(?:\n\n|\Z)", re.I | re.S),
    re.compile(r"all qualified applicants will receive consideration.*?(?:\n\n|\Z)", re.I | re.S),
    re.compile(r"(?:cookie|privacy)\s+(?:policy|notice).*?(?:\n\n|\Z)", re.I | re.S),
    re.compile(r"by clicking\s+[\"']?apply.*?(?:\n\n|\Z)", re.I | re.S),
    re.compile(r"accommodation(?:s)?\s+(?:for|are available).*?disabilit.*?(?:\n\n|\Z)", re.I | re.S),
]


def clean_job_description(raw_description: str) -> str:
    """Strip HTML tags, noisy formatting, and EEO/legal boilerplate from a job description."""
    if not raw_description:
        return ""

    text = raw_description
    if "<" in text and ">" in text:
        soup = BeautifulSoup(text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text(separator="\n")

    # Normalize bullet symbols and whitespace
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[•▪◦●■]+", "-", text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()

    for pattern in _BOILERPLATE_PATTERNS:
        normalized = pattern.sub("", normalized).strip()

    return re.sub(r"\n{3,}", "\n\n", normalized).strip()
