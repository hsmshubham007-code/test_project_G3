from dataclasses import dataclass
from pathlib import Path

TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
PDF_SUFFIXES = {".pdf"}
MAX_CHUNK_CHARS = 1500


@dataclass(frozen=True)
class Passage:
    text: str
    source: str
    chunk_id: str


def _read_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        return ""
    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n\n".join(pages)


def read_document(path: Path) -> str:
    if path.suffix.lower() in PDF_SUFFIXES:
        return _read_pdf(path)
    return path.read_text(encoding="utf-8", errors="replace")


def chunk_text(text: str, source: str) -> list[Passage]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(para) > MAX_CHUNK_CHARS:
            if current:
                chunks.append(current)
                current = ""
            for start in range(0, len(para), MAX_CHUNK_CHARS):
                chunks.append(para[start : start + MAX_CHUNK_CHARS])
            continue
        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) > MAX_CHUNK_CHARS and current:
            chunks.append(current)
            current = para
        else:
            current = candidate
    if current:
        chunks.append(current)
    return [
        Passage(text=c, source=source, chunk_id=f"{source}#{i + 1}")
        for i, c in enumerate(chunks)
    ]


def load_policy_passages(policy_dir: str | Path) -> list[Passage]:
    root = Path(policy_dir)
    if not root.exists():
        raise FileNotFoundError(f"Policy directory not found at: {root}")
    passages: list[Passage] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix in TEXT_SUFFIXES or suffix in PDF_SUFFIXES:
            text = read_document(path)
            if text.strip():
                passages.extend(chunk_text(text, path.name))
    return passages
