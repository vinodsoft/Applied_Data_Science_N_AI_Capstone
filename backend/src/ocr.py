import shutil
from pathlib import Path

from PIL import Image
import pytesseract

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
DEFAULT_IMAGE_PATH = RAW_DIR / "sample.png"


def ensure_tesseract_available() -> str:
    """Return the Tesseract executable path or raise a helpful error."""
    tesseract_path = shutil.which("tesseract")
    if not tesseract_path:
        raise RuntimeError(
            "Tesseract is not installed or is not on PATH. "
            "Install it with 'sudo apt-get update && sudo apt-get install -y tesseract-ocr' "
            "or 'brew install tesseract'."
        )

    pytesseract.pytesseract.tesseract_cmd = tesseract_path
    return tesseract_path


def extract_text(image_path: str | Path = DEFAULT_IMAGE_PATH) -> str:
    """OCR text from an image file."""
    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    ensure_tesseract_available()

    with Image.open(image_path) as img:
        return pytesseract.image_to_string(img)


def main() -> None:
    text = extract_text(DEFAULT_IMAGE_PATH)
    print(text)


if __name__ == "__main__":
    main()