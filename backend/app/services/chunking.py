"""Split extracted pages into overlapping chunks, keeping headings together when they fit."""

import re

from langchain_text_splitters import RecursiveCharacterTextSplitter


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 80:
        return False
    if stripped.startswith("#"):
        return True
    letters = [char for char in stripped if char.isalpha()]
    return len(letters) >= 4 and all(char.isupper() for char in letters)


def split_headings(text: str) -> list[str]:
    sections: list[str] = []
    current: list[str] = []
    for line in text.split("\n"):
        if is_heading(line) and any(part.strip() for part in current):
            sections.append("\n".join(current).strip())
            current = [line]
        else:
            current.append(line)
    if any(part.strip() for part in current):
        sections.append("\n".join(current).strip())
    return [section for section in sections if section]


def split_large(text: str, chunk_size: int, overlap: int) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    pieces: list[str] = []
    current = ""
    for section in split_headings(text):
        if len(section) > chunk_size:
            if current:
                pieces.extend(splitter.split_text(current))
                current = ""
            pieces.extend(splitter.split_text(section))
            continue
        combined = f"{current}\n\n{section}".strip() if current else section
        if len(combined) <= chunk_size:
            current = combined
        else:
            pieces.append(current)
            current = section
    if current:
        pieces.append(current)
    return [piece.strip() for piece in pieces if piece.strip()]


def chunk_pages(pages: list[tuple[int, str]], chunk_size: int, overlap: int) -> list[dict]:
    chunks: list[dict] = []
    for page_no, raw in pages:
        text = clean_text(raw)
        if not text:
            continue
        for piece in split_large(text, chunk_size, overlap):
            chunks.append(
                {
                    "text": piece,
                    "page_start": page_no,
                    "page_end": page_no,
                    "chunk_index": len(chunks),
                }
            )
    return chunks
