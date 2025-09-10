"""
PDF Utilities

Render PDF pages to images using best available backend:
- Prefer PyMuPDF (fitz) if installed
- Fallback to pdfplumber's page.to_image if available

All operations are best-effort and fail gracefully without crashing callers.
"""

from __future__ import annotations

import os
from typing import List, Optional, Dict, Any

try:
    import fitz  # PyMuPDF
except Exception:
    fitz = None  # type: ignore

try:
    import pdfplumber
except Exception:
    pdfplumber = None  # type: ignore

from config.logging_config import get_logger
pdf_tools_logger = get_logger("pdf_tools", extra={"service":"pdf"})
from logs.logger import setup_logger

logger = setup_logger("pdf_tools", "logs/pdf_tools.log")


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def pdf_render_pages(
    pdf_path: str,
    output_dir: str,
    dpi: int = 150,
    max_pages: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Render PDF pages to images. Returns mapping of page number to file path.
    """
    try:
        _ensure_dir(output_dir)
        images: Dict[int, str] = {}
        if fitz is not None:
            try:
                doc = fitz.open(pdf_path)  # type: ignore
                zoom = dpi / 72.0  # 72 dpi baseline
                mat = fitz.Matrix(zoom, zoom)  # type: ignore
                n = len(doc)
                limit = min(n, max_pages or n)
                for i in range(limit):
                    page = doc.load_page(i)
                    pix = page.get_pixmap(matrix=mat)
                    out_path = os.path.join(output_dir, f"page_{i+1:03d}.png")
                    pix.save(out_path)
                    images[i+1] = out_path
                doc.close()
                return {"success": True, "images": images, "engine": "pymupdf"}
            except Exception as e:
                logger.warning(f"PyMuPDF render failed: {e}")

        # Fallback: pdfplumber (low-fidelity, slower; requires Pillow backend)
        if pdfplumber is not None:
            try:
                with pdfplumber.open(pdf_path) as pdf:
                    total = len(pdf.pages)
                    limit = min(total, max_pages or total)
                    for i in range(limit):
                        page = pdf.pages[i]
                        # pdfplumber's to_image may rely on Pillow; if missing, it raises
                        try:
                            im = page.to_image(resolution=dpi)
                            out_path = os.path.join(output_dir, f"page_{i+1:03d}.png")
                            im.save(out_path, format="PNG")
                            images[i+1] = out_path
                        except Exception as e:
                            logger.warning(f"pdfplumber to_image failed on page {i+1}: {e}")
                if images:
                    return {"success": True, "images": images, "engine": "pdfplumber"}
            except Exception as e:
                logger.warning(f"pdfplumber render failed: {e}")

        return {"success": False, "error": "No PDF rendering backend available (install PyMuPDF or enable pdfplumber imaging)"}
    except Exception as e:
        logger.error(f"pdf_render_pages failed: {e}")
        return {"success": False, "error": str(e)}
