"""Generate the original, fictional fixtures shipped with the project."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen.canvas import Canvas

out=Path(__file__).resolve().parents[1]/"samples"
out.mkdir(exist_ok=True)
lines=["Synthetic laboratory report","Avery Demo","Hemoglobin 12.4 g/dL","Serum sodium 138 mmol/L","Collection date unknown"]
pdf=Canvas(str(out/"lab-report.pdf"),invariant=1)
for i,line in enumerate(lines):
    pdf.setFont("Helvetica",16)
    pdf.drawString(48,750-i*45,line)
pdf.save()
image=Image.new("RGB",(1400,600),"white")
draw=ImageDraw.Draw(image)
font=ImageFont.load_default(size=43)
for i,line in enumerate(lines):
    draw.text((50,45+85*i),line,fill="black",font=font)
image.save(out/"lab-scan.png")
image.save(out/"lab-scan.jpg",quality=90)
image.save(out/"scanned-report.pdf","PDF",resolution=140)

