from io import BytesIO
import pdfplumber

class PdfExtractError(Exception):
    pass

def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    try:
        texts: list[str] = []
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    texts.append(t)
        return "\n\n".join(texts).strip()
    except Exception as e:
        raise PdfExtractError(str(e)) from e
