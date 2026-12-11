"""Parse documents in a time-bounded subprocess with page, pixel and text limits."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageOps
import pypdfium2 as pdfium

MAX_PAGES, MAX_PIXELS, MAX_TEXT = 8, 16_000_000, 32000


def recognize(image):
    working = ImageOps.autocontrast(ImageOps.grayscale(ImageOps.exif_transpose(image)))
    if working.width < 1200:
        scale = min(2,1200 / working.width,3000 / max(working.size))
        if scale > 1:
            working = working.resize((round(working.width*scale),round(working.height*scale)))
    working.thumbnail((3200,3200))
    with tempfile.TemporaryDirectory() as tmp:
        name = str(Path(tmp) / "scan.png")
        working.save(name)
        if shutil.which("tesseract"):
            args = ["tesseract",name,"stdout","-l","eng","--psm","6"]
            engine = "Tesseract"
        elif os.name == "nt":
            args = ["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
                    "-File",str(Path(__file__).with_name("windows_ocr.ps1")),name]
            engine = "Windows OCR"
        else:
            return "", "OCR engine unavailable"
        try:
            result = subprocess.run(args,capture_output=True,timeout=18,check=True)
            return result.stdout.decode("utf-8","replace").strip(), engine
        except (subprocess.SubprocessError, OSError):
            return "", engine + " unavailable"


def parse(content, mime):
    parts, engines, incomplete = [], [], False
    if mime == "application/pdf":
        with pdfium.PdfDocument(content) as pdf:
            if not 1 <= len(pdf) <= MAX_PAGES:
                raise ValueError("Use a PDF with 1–8 pages.")
            for page in pdf:
                textpage = page.get_textpage()
                text = textpage.get_text_bounded().strip()
                textpage.close()
                method = "PDF text"
                if len(text) < 24:
                    w,h = page.get_size()
                    if not 0 < max(w,h) <= 12000 or min(w,h)<=0:
                        raise ValueError("Unsupported PDF page dimensions.")
                    bitmap = page.render(scale=min(2.8,2400/max(w,h)))
                    scan,method = recognize(bitmap.to_pil())
                    bitmap.close()
                    text = scan or text
                page.close()
                incomplete |= not bool(text)
                parts.append(text)
                engines.append(method)
    else:
        with Image.open(io.BytesIO(content)) as im:
            if im.format != {"image/png":"PNG","image/jpeg":"JPEG"}[mime] or im.width * im.height > MAX_PIXELS:
                raise ValueError("Unsupported image or image exceeds 16 megapixels.")
            im.load()
            text,method = recognize(im)
            parts,engines = [text],[method]
    text = "\n\n".join(parts).replace("\x00","").strip()
    if len(text)>MAX_TEXT:
        raise ValueError("Split the document into smaller files.")
    return {"text":text,"engine":" + ".join(dict.fromkeys(engines)),
            "status":"review" if text and not incomplete else "failed"}


def extract(content, mime):
    from .http import Problem
    if mime not in ("application/pdf","image/png","image/jpeg"):
        raise Problem(415,"Upload a PDF, PNG or JPEG.")
    magic = {"application/pdf":b"%PDF-","image/png":b"\x89PNG\r\n\x1a\n","image/jpeg":b"\xff\xd8\xff"}[mime]
    if not content.startswith(magic):
        raise Problem(422,"File content does not match its type.")
    try:
        task = subprocess.run([sys.executable,"-m","app.ocr",mime],input=content,capture_output=True,
                              cwd=Path(__file__).resolve().parents[1],timeout=65)
        if task.returncode:
            raise Problem(422,"Unreadable, encrypted or oversized document. Use up to eight pages or 16 MP.")
        return json.loads(task.stdout)
    except subprocess.TimeoutExpired:
        raise Problem(422,"Processing timed out. Split or rescan the document.")


if __name__ == "__main__":
    result = parse(sys.stdin.buffer.read(),sys.argv[1])
    sys.stdout.buffer.write(json.dumps(result).encode())

