"""Извлечение текста из DOCX/PDF и нарезка на чанки."""
import io
import re

CHUNK_SIZE = 400   # символов: модель эмбеддингов обрезает длинный текст (около 128 токенов)
OVERLAP = 80       # перекрытие, чтобы мысль не терялась на границе
HEADING = re.compile(r"^\d+\.\s+\S.{0,80}$")  # "2. Порядок оформления"


def extract_lines(name, data):
    ext = name.lower().rsplit(".", 1)[-1]
    if ext == "docx":
        from docx import Document
        doc = Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            lines += [" | ".join(c.text for c in row.cells) for row in table.rows]
    elif ext == "pdf":
        from pypdf import PdfReader
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        lines = text.split("\n")
    else:
        raise ValueError(f"неподдерживаемый формат: {name}")
    return [" ".join(s.split()) for s in lines if s.strip()]


def split_sections(lines):
    """[(заголовок раздела, текст раздела)]. Строки PDF склеиваются обратно в абзацы."""
    sections, title, body = [], "", []
    for line in lines:
        if HEADING.match(line) and not line.endswith((".", ";", ",")):
            if body:
                sections.append((title, " ".join(body)))
            title, body = line, []
        else:
            body.append(line)
    if body:
        sections.append((title, " ".join(body)))
    return sections


def split_text(text, size=CHUNK_SIZE, overlap=OVERLAP):
    """Режет по границам предложений; соседние чанки перекрываются."""
    sentences = []
    for s in re.split(r"(?<=[.!?;])\s+", text):
        while len(s) > size:                    # очень длинное предложение режем по пробелу
            cut = s.rfind(" ", 0, size)
            cut = cut if cut > 0 else size
            sentences.append(s[:cut])
            s = s[cut:].strip()
        if s:
            sentences.append(s)
    chunks, cur = [], []
    for s in sentences:
        if cur and len(" ".join(cur + [s])) > size:
            chunks.append(" ".join(cur))
            tail = []
            for prev in reversed(cur):          # перекрытие из последних предложений
                if len(" ".join([prev] + tail)) > overlap:
                    break
                tail.insert(0, prev)
            cur = tail if len(" ".join(tail + [s])) <= size else []
        cur.append(s)
    if cur:
        chunks.append(" ".join(cur))
    return chunks


def make_chunks(name, data):
    """Файл -> [(раздел, текст чанка)]."""
    return [(title, piece)
            for title, text in split_sections(extract_lines(name, data))
            for piece in split_text(text)]
