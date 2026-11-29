
from pathlib import Path

from pypdf import PdfReader
from docx import Document


def extract_text_from_cv(file_path: str) -> str:

    path = Path(file_path)
    extension = path.suffix.lower()

    # Extraction depuis PDF
    if extension == ".pdf":
        reader = PdfReader(str(path))

        text = []

        for page in reader.pages:
            page_text = page.extract_text() or ""
            text.append(page_text)

        return "\n".join(text).strip()

    # Extraction depuis Word
    elif extension == ".docx":
        document = Document(str(path))

        paragraphs = [
            paragraph.text
            for paragraph in document.paragraphs
        ]

        return "\n".join(paragraphs).strip()

    else:
        raise ValueError("Format de fichier non supporté")
