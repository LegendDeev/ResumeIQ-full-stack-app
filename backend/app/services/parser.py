"""Resume file validation, layout inspection, text extraction, and OCR fallback (Section 5.12)."""

import io
import zipfile
from dataclasses import dataclass, field
import fitz  # PyMuPDF
import pdfplumber
import docx
from PIL import Image

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None


MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB (FR-2.1, Section 10.3.2)
MIN_RECOGNIZED_CHARS = 100  # Section 5.12 Decision Tree


class FileValidationError(ValueError):
    """Raised when an uploaded file fails validation or extraction checks."""


@dataclass
class ExtractedDocument:
    """Result of file extraction plus layout signals for ATS checks."""

    raw_text: str
    file_type: str  # "pdf" or "docx"
    page_count: int = 1
    used_ocr: bool = False
    has_tables_or_multicol: bool = False
    image_heavy_pages: int = 0
    warnings: list[str] = field(default_factory=list)


def validate_file_signature_and_safety(filename: str, content: bytes) -> str:
    """Validate file size, extension, magic bytes, and scan for unsafe payloads (FR-2.1..2.3)."""
    if not content:
        raise FileValidationError("Uploaded file is empty (0 bytes).")
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise FileValidationError("File size exceeds the 5 MB limit.")

    lower_name = (filename or "").lower()
    if lower_name.endswith(".pdf"):
        if not content.lstrip()[:8].startswith(b"%PDF-"):
            raise FileValidationError("Invalid PDF signature: file content does not match PDF format.")
        # Basic embedded JavaScript / launch-action scan (FR-2.3)
        head_tail = content[:200_000] + content[-100_000:]
        if b"/JavaScript" in head_tail or b"/JS " in head_tail or b"/Launch" in head_tail:
            raise FileValidationError("PDF contains potentially unsafe embedded scripts or actions.")
        return "pdf"

    if lower_name.endswith(".docx"):
        if not content.startswith(b"PK\x03\x04"):
            raise FileValidationError("Invalid DOCX signature: file is not a valid OOXML archive.")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = set(zf.namelist())
                if "[Content_Types].xml" not in names or not any(n.startswith("word/") for n in names):
                    raise FileValidationError("Corrupted or invalid DOCX archive structure.")
                # Reject macro-enabled payloads disguised as docx
                if any("vbaProject.bin" in n for n in names):
                    raise FileValidationError("DOCX contains embedded macros which are not permitted.")
        except zipfile.BadZipFile as exc:
            raise FileValidationError("Corrupted DOCX file.") from exc
        return "docx"

    raise FileValidationError("Unsupported file type. Please upload a PDF or DOCX resume.")


def _extract_pdf(content: bytes) -> ExtractedDocument:
    """Extract text and layout signals from PDF; fallback to Tesseract OCR for scanned PDFs."""
    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise FileValidationError("Corrupted or unreadable PDF file.") from exc

    if doc.is_encrypted or doc.needs_pass:
        doc.close()
        raise FileValidationError("Password-protected PDF files are not supported.")

    page_count = len(doc)
    if page_count == 0:
        doc.close()
        raise FileValidationError("PDF file contains no pages.")

    text_chunks: list[str] = []
    image_heavy_pages = 0
    has_multicol = False

    for page in doc:
        page_text = (page.get_text("text") or "").strip()
        if page_text:
            text_chunks.append(page_text)
        else:
            if len(page.get_images()) > 0:
                image_heavy_pages += 1

        # Detect multi-column layout via x0 spread of non-trivial text blocks
        blocks = page.get_text("blocks")
        x_positions = [round(b[0], -1) for b in blocks if len(b) >= 5 and isinstance(b[4], str) and len(b[4].strip()) > 20]
        if len(set(x_positions)) >= 3 and any(x > 250 for x in x_positions) and any(x < 120 for x in x_positions):
            has_multicol = True

    combined_text = "\n".join(text_chunks).strip()
    used_ocr = False
    warnings: list[str] = []

    # Check pdfplumber for tables as well
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for p in pdf.pages[:3]:
                if p.extract_tables():
                    has_multicol = True
                    break
    except Exception:
        pass

    # OCR fallback when text layer is absent/sparse (Section 5.12 Decision Tree)
    if len(combined_text) < MIN_RECOGNIZED_CHARS:
        ocr_chunks: list[str] = []
        if pytesseract is not None:
            for page in doc:
                try:
                    pix = page.get_pixmap(dpi=200)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    ocr_text = pytesseract.image_to_string(img)
                    if ocr_text.strip():
                        ocr_chunks.append(ocr_text.strip())
                except Exception:
                    continue
        if ocr_chunks:
            combined_text = "\n".join(ocr_chunks).strip()
            used_ocr = True
            warnings.append("Resume appeared scanned; text was extracted via OCR.")
        else:
            doc.close()
            raise FileValidationError(
                "Unreadable resume: fewer than 100 characters could be extracted (and OCR produced no text)."
            )

    doc.close()

    if len(combined_text) < MIN_RECOGNIZED_CHARS:
        raise FileValidationError("Unreadable resume: extracted text is shorter than 100 characters.")

    return ExtractedDocument(
        raw_text=combined_text,
        file_type="pdf",
        page_count=page_count,
        used_ocr=used_ocr,
        has_tables_or_multicol=has_multicol,
        image_heavy_pages=image_heavy_pages,
        warnings=warnings,
    )


def _extract_docx(content: bytes) -> ExtractedDocument:
    """Extract text and table layout signals from DOCX."""
    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as exc:
        raise FileValidationError("Corrupted or password-protected DOCX file.") from exc

    paragraphs = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
    table_lines: list[str] = []
    has_tables = len(document.tables) > 0
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                table_lines.append(" | ".join(cells))

    combined = "\n".join(paragraphs + table_lines).strip()
    if len(combined) < MIN_RECOGNIZED_CHARS:
        raise FileValidationError("Unreadable resume: fewer than 100 characters found in DOCX.")

    approx_pages = max(1, (len(combined) // 2800) + 1)
    return ExtractedDocument(
        raw_text=combined,
        file_type="docx",
        page_count=approx_pages,
        used_ocr=False,
        has_tables_or_multicol=has_tables,
        image_heavy_pages=0,
    )


def validate_and_extract_resume(filename: str, content: bytes) -> ExtractedDocument:
    """Run full Section 5.12 validation and extraction decision tree."""
    file_type = validate_file_signature_and_safety(filename, content)
    if file_type == "pdf":
        return _extract_pdf(content)
    return _extract_docx(content)
