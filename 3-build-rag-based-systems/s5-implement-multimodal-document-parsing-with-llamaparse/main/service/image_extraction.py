"""Image Extraction Service Module
Handles image extraction operations from PDF documents.

This module provides:
- Image extraction interface for PDF files
"""
import logging
import os
from typing import List, Dict, Any

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


def extract_images_from_pdf(pdf_path: str, output_dir: str) -> List[Dict[str, Any]]:
    """
    Extract images from a PDF document.

    Args:
        pdf_path: Path to the PDF file
        output_dir: Directory to save extracted images

    Returns:
        List of dictionaries containing image information:
        - path: Path to the extracted image file
        - page: Page number (0-indexed)
        - image_index: Index of the image on the page

    Returns an empty list if no images are found.
    """
    logger.info(f"Extracting images from PDF: {pdf_path}")
    logger.info(f"Output directory: {output_dir}")

    os.makedirs(output_dir, exist_ok=True)

    images: List[Dict[str, Any]] = []
    doc = fitz.open(pdf_path)
    try:
        for page_number in range(len(doc)):
            page = doc.load_page(page_number)
            for image_index, image_info in enumerate(page.get_images(full=True)):
                xref = image_info[0]
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]

                image_filename = f"page{page_number}_img{image_index}.{image_ext}"
                image_path = os.path.join(output_dir, image_filename)
                with open(image_path, "wb") as f:
                    f.write(image_bytes)

                images.append({
                    "path": image_path,
                    "page": page_number,
                    "image_index": image_index,
                })
    finally:
        doc.close()

    logger.info(f"Extracted {len(images)} image(s) from PDF")
    return images
