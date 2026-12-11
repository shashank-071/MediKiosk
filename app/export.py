from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from .summary import LABELS


def render(patient, summary, body):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer,leftMargin=18*mm,rightMargin=18*mm,
                            title="Approved encounter summary",author="MediKiosk")
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#174d46")
    story = []
    def write(text,style):
        story.append(Paragraph(escape(str(text)).replace("\n","<br/>"),styles[style]))
    write("MediKiosk | Approved encounter summary","Title")
    for text in [patient["name"]+" · "+patient["id"],"Visit "+summary["record"],
                 "Reviewed by "+summary["doctor_name"]+" · "+summary["approved"],
                 "Academic demonstration. Not clinically validated."]:
        write(text,"Normal")
    for key,title in LABELS.items():
        write(title,"Heading3")
        for row in body["sections"][key]:
            write(row["text"],"BodyText")
            write("Source: "+row["source"],"Italic")
        if not body["sections"][key]:
            write("No evidence selected.","Normal")
    if body["doctor_note"]:
        write("Doctor's review note","Heading3")
        write(body["doctor_note"],"BodyText")
    story.append(Spacer(1,6))
    write("Summary ID "+summary["id"],"Italic")
    doc.build(story)
    return buffer.getvalue()

