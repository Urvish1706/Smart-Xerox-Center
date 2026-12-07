import os
import io
from pathlib import Path
from PIL import Image
import pymupdf as fitz


class DocumentProcessingService:
    @staticmethod
    def get_pdf_page_count(file_path):
        """
        Detects exact page count of a PDF using PyMuPDF.
        """
        try:
            doc = fitz.open(file_path)
            count = len(doc)
            doc.close()
            return count
        except Exception as e:
            return 1

    @staticmethod
    def parse_page_range(range_str, total_pages):
        """
        Parses page strings like '1-5, 8, 11-14' into a sorted list of unique 1-indexed page numbers.
        If empty or 'ALL', returns all pages 1 to total_pages.
        """
        if not range_str or range_str.strip().upper() == 'ALL':
            return list(range(1, total_pages + 1))

        pages = set()
        parts = [p.strip() for p in range_str.split(',') if p.strip()]

        for part in parts:
            if '-' in part:
                try:
                    start_str, end_str = part.split('-', 1)
                    start = int(start_str.strip())
                    end = int(end_str.strip())
                    start = max(1, min(start, total_pages))
                    end = max(1, min(end, total_pages))
                    if start <= end:
                        pages.update(range(start, end + 1))
                    else:
                        pages.update(range(end, start + 1))
                except ValueError:
                    continue
            else:
                try:
                    num = int(part)
                    if 1 <= num <= total_pages:
                        pages.add(num)
                except ValueError:
                    continue

        if not pages:
            return list(range(1, total_pages + 1))

        return sorted(list(pages))

    @staticmethod
    def generate_pdf_thumbnail(file_path, output_path, max_dim=400):
        """
        Renders the first page of a PDF as a JPEG thumbnail.
        """
        try:
            doc = fitz.open(file_path)
            if len(doc) == 0:
                doc.close()
                return None
            first_page = doc[0]
            # Zoom matrix for good preview clarity
            pix = first_page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
            img_data = pix.tobytes("png")
            doc.close()

            image = Image.open(io.BytesIO(img_data))
            image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            image.convert('RGB').save(output_path, 'JPEG', quality=85)
            return output_path
        except Exception as e:
            return None

    @staticmethod
    def generate_image_thumbnail(file_path, output_path, max_dim=400):
        """
        Creates a thumbnail for uploaded JPG/PNG image files.
        """
        try:
            image = Image.open(file_path)
            image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            image.convert('RGB').save(output_path, 'JPEG', quality=85)
            return output_path
        except Exception as e:
            return None

    @classmethod
    def process_uploaded_document(cls, file_path, original_filename, thumbnail_output_path):
        """
        Inspects uploaded document, determines page count and generates preview.
        """
        ext = os.path.splitext(original_filename)[1].lower()
        if ext == '.pdf':
            file_type = 'PDF'
            pages = cls.get_pdf_page_count(file_path)
            cls.generate_pdf_thumbnail(file_path, thumbnail_output_path)
        elif ext in ['.jpg', '.jpeg', '.png']:
            file_type = ext.replace('.', '').upper()
            pages = 1
            cls.generate_image_thumbnail(file_path, thumbnail_output_path)
        else:
            file_type = 'OTHER'
            pages = 1

        return {
            'file_type': file_type,
            'pages': max(1, pages),
            'thumbnail': thumbnail_output_path
        }
