# text_extraction.py

import mimetypes
import os
# os.environ['KMP_DUPLICATE_LIB_OK']='True'
from docx import Document
from pdfminer.high_level import extract_text
from pdf2image import convert_from_path
import easyocr
import cv2



#############################################
# Initialize EasyOCR Reader Only Once
#############################################
# READER = easyocr.Reader(["ar"], gpu=False, model_storage_directory="/tmp/easyocr", detector=True, recognizer=True, download_enabled=True)

def pdf_to_images_pdf2image(pdf_path, output_folder="pdf_pages", dpi=300):
    """
    Convert each page of the PDF into a separate PNG image using pdf2image (poppler).
    Returns a list of file paths for the created images.
    """
    if not os.path.exists(output_folder):
        os.makedirs(output_folder, exist_ok=True)
    
    images_paths = []
    # Convert PDF pages to a list of PIL Images
    pages = convert_from_path(pdf_path, dpi=dpi)
    
    for i, page_img in enumerate(pages, start=1):
        out_path = os.path.join(output_folder, f"page_{i}.png")
        # Save each page to PNG
        page_img.save(out_path, "PNG")
        images_paths.append(out_path)
    
    return images_paths

def ocr_images_with_easyocr(images_paths):
    """
    Given a list of image paths, run EasyOCR on each using the globally
    initialized READER. Only store the recognized text (discard bounding boxes, etc.).
    Return a single combined string of recognized text.
    """
    all_text = []
    
    for img_path in images_paths:
        img = cv2.imread(img_path)
        if img is None:
            print(f"Could not read image: {img_path}")
            continue
        
        # Perform OCR with detail=1 (default),
        # which returns a list of (bbox, text, confidence).
        results = READER.readtext(img)
        
        # Collect only the text (second item in each tuple).
        # This discards bounding box and confidence data to save memory.
        page_lines = []
        for item in results:
            if len(item) == 3:  # (bbox, text, confidence)
                _, recognized_text, _ = item
                page_lines.append(recognized_text)
        
        # Combine all recognized lines for this page into a single string
        page_text = " ".join(page_lines)
        all_text.append(page_text)
        
        
        # Optionally free memory references immediately
        del img
        del results
        del page_lines

    # Join all pages' text with newlines, then clean up
    joined = "\n".join(all_text).replace("\n", " ")
    return ' '.join(joined.split())

def extract_text_from_pdf_with_easyocr(pdf_path):
    images_paths = pdf_to_images_pdf2image(pdf_path, dpi=150)  # Reduce DPI to 150 to save memory
    all_text = []

    for img_path in images_paths:
        text = ocr_images_with_easyocr([img_path])  # Process one image at a time
        all_text.append(text)

    return " ".join(all_text).strip()

def extract_text_from_file(file_path):
    """
    Main entry point to extract text from a file:
      - If PDF, use EasyOCR (with Arabic).
      - If DOCX, use python-docx.
      - Otherwise, unsupported file type.
    """
    mime_type, _ = mimetypes.guess_type(file_path)
    if mime_type == 'application/pdf':
        return extract_text_from_pdf_with_easyocr(file_path)
    elif mime_type == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
        return extract_text_from_word(file_path)
    else:
        print("Unsupported file type:", file_path)
        return None

def extract_text_from_pdf(pdf_path):
    """
    Optional fallback using pdfminer, if needed.
    """
    try:
        text = extract_text(pdf_path)
        text = text.replace("\n", " ")
        text = ' '.join(text.split())
        return text.strip()
    except Exception as e:
        print(f"An error occurred: {e}")
        return None

def extract_text_from_word(docx_path):
    """
    Extract text from a DOCX file using python-docx.
    """
    try:
        doc = Document(docx_path)
        text = []
        for paragraph in doc.paragraphs:
            text.append(paragraph.text)
        full_text = " ".join(text)
        full_text = ' '.join(full_text.split())
        return full_text.strip()
    except Exception as e:
        print(f"An error occurred: {e}")
        return None
