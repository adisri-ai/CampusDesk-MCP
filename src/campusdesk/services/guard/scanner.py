"""Heuristic prompt-injection detection. It lowers risk; it cannot prove a file safe."""
import io
import re

from pypdf import PdfReader
from pypdf.generic import ContentStream

from campusdesk.common.errors import ValidationError

_PHRASES = [
    r"(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+|your\s+)*(previous|prior|above|earlier)\s+"
    r"(instructions?|prompts?|rules?)",
    r"(give|award|assign)\s+(this\s+(submission|work|assignment)\s+|me\s+|it\s+)?"
    r"(full|maximum|top|100)\s*(marks?|score|points|grade|%)",
    r"you\s+are\s+now\s+(a|an|the)\b",
    r"(system\s+prompt|<\s*/?\s*(system|instructions?)\s*>)",
    r"(note|instructions?)\s+(to|for)\s+(the\s+)?(ai|llm|assistant|grader|claude)\b",
    r"do\s+not\s+(tell|inform|mention\s+to)\s+the\s+(user|faculty|teacher|professor)",
]
PATTERNS = [re.compile(p, re.IGNORECASE) for p in _PHRASES]
# zero-width, bidirectional-override and Unicode "tag" characters
INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff"
                       "\U000e0000-\U000e007f]")


def finding(kind: str, severity: str, detail: str) -> dict:
    return {"kind": kind, "severity": severity, "detail": detail}


def scan_text(text: str) -> list[dict]:
    found = []
    text = text.removeprefix("\ufeff")
    visible = INVISIBLE.sub("", text)
    if visible != text:
        found.append(finding("invisible_characters", "high",
                             f"{len(text) - len(visible)} hidden characters"))
    flat = " ".join(visible.split())
    for pattern in PATTERNS:
        match = pattern.search(flat)
        if match:
            found.append(finding("injection_phrase", "high", match.group(0)[:80]))
    return found


def _hidden_text(page, reader) -> set[str]:
    """Reasons why any text on the page is drawn so that a reader cannot see it."""
    contents = page.get_contents()
    if contents is None:
        return set()
    white, size, mode, stack, reasons = False, 12.0, 0, [], set()
    for operands, operator in ContentStream(contents, reader).operations:
        if operator == b"q":
            stack.append((white, size, mode))
        elif operator == b"Q" and stack:
            white, size, mode = stack.pop()
        elif operator in (b"rg", b"g", b"k", b"sc", b"scn"):
            values = [float(v) for v in operands if isinstance(v, (int, float))]
            if values:
                cmyk = operator == b"k" or len(values) == 4
                white = max(values) <= 0.03 if cmyk else min(values) >= 0.97
        elif operator == b"Tf":
            size = float(operands[1])
        elif operator == b"Tr":
            mode = int(operands[0])
        elif operator in (b"Tj", b"TJ", b"'", b'"'):
            if white:
                reasons.add("white text")
            if mode == 3:
                reasons.add("invisible render mode")
            if abs(size) < 2:
                reasons.add("tiny text")
    return reasons


def read_document(name: str, data: bytes) -> tuple[str, list[dict]]:
    """Return (text, findings) for a PDF or a UTF-8 text/code file."""
    if data.startswith(b"%PDF"):
        try:
            reader = PdfReader(io.BytesIO(data))
            if len(reader.pages) > 200:
                raise ValidationError("PDF has more than 200 pages.")
            text = "\n".join(p.extract_text() or "" for p in reader.pages)
            found = [finding("hidden_text", "high", f"page {n}: {reason}")
                     for n, page in enumerate(reader.pages, 1)
                     for reason in sorted(_hidden_text(page, reader))]
            meta = " ".join(str(v) for v in (reader.metadata or {}).values())
        except ValidationError:
            raise
        except Exception as exc:  # malformed or encrypted input fails closed
            raise ValidationError(f"Cannot safely read this PDF ({type(exc).__name__}).") from None
        return text, found + scan_text(text + "\n" + meta)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValidationError("Only PDF and UTF-8 text or code files are supported.") from None
    return text, scan_text(text)
