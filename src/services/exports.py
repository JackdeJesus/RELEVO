import csv
from datetime import UTC, datetime, timedelta
from io import BytesIO, StringIO
from uuid import NAMESPACE_URL, uuid5
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate


def describe_activity(activity):
    if not activity.day:
        return "Fecha pendiente de confirmar"
    day = activity.day.strftime("%d/%m/%Y")
    if not activity.starts:
        return f"{day} · Hora pendiente de confirmar"
    start = activity.starts.isoformat(timespec="minutes")
    end = activity.ends.isoformat(timespec="minutes") if activity.ends else "Fin pendiente de confirmar"
    return f"{day} · {start} – {end}"


def manual_pdf(request, package):
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    for name in ("Title", "Heading2", "Heading3"):
        styles[name].textColor = colors.HexColor("#204C40")
    story = []

    def add(value, style="BodyText"):
        story.append(Paragraph(escape(value).replace("\n", "<br/>"), styles[style]))

    add("RELEVO · Manual de transferencia", "Title")
    add(f"{request.owner} → {request.delegate}".replace("→", "a"))
    add(f"Ausencia del {request.start:%d/%m/%Y} al {request.end:%d/%m/%Y}")
    add("Resumen", "Heading2")
    add(package.summary)
    add("Responsabilidades", "Heading2")
    for responsibility in package.responsibilities:
        add(f"{responsibility.title} · Prioridad {responsibility.priority.lower()}", "Heading3")
        add(responsibility.instructions)
    add("Actividades", "Heading2")
    for activity in package.activities:
        add(f"{activity.title} · Prioridad {activity.priority.lower()}", "Heading3")
        add(describe_activity(activity))
        add(activity.instructions)
        if activity.dependencies:
            add("Depende de " + ", ".join(activity.dependencies))
    for title, items in (("Advertencias", package.warnings), ("Pendientes de confirmar", package.pending)):
        if items:
            add(title, "Heading2")
            for item in items:
                add("• " + item)
    SimpleDocTemplate(buffer, title="RELEVO — Manual de transferencia").build(story)
    return buffer.getvalue()


MEXICO_CITY = "America/Mexico_City"
INVALID_ICS_TEXT = str.maketrans("", "", "".join(
    chr(code) for code in (*range(32), 127) if code not in (9, 10, 13)
))


def ical_text(value):
    value = value.translate(INVALID_ICS_TEXT)
    return (value.replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n")
            .replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,"))


def fold_line(line):
    parts = [bytearray()]
    for char in line:
        encoded = char.encode("utf-8")
        if len(parts[-1]) + len(encoded) > 75:
            parts.append(bytearray(b" "))
        parts[-1].extend(encoded)
    return b"\r\n".join(parts)


def calendar_ics(request, package):
    if not any(activity.day for activity in package.activities):
        return b""
    zone = ZoneInfo(MEXICO_CITY)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//RELEVO//Calendario de relevo//ES",
             "CALSCALE:GREGORIAN"]
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    for index, activity in enumerate(package.activities):
        if activity.day is None:
            continue
        uid = uuid5(NAMESPACE_URL, f"{request.model_dump_json()}:{index}:{activity.model_dump_json()}")
        description = f"{describe_activity(activity)}\n{activity.instructions}"
        if activity.dependencies:
            description += "\nDepende de " + ", ".join(activity.dependencies)
        lines.extend(["BEGIN:VEVENT", f"UID:{uid}@relevo.local", f"DTSTAMP:{stamp}",
                      "SUMMARY:" + ical_text(activity.title), "DESCRIPTION:" + ical_text(description)])
        if activity.starts:
            start = datetime.combine(activity.day, activity.starts, zone).astimezone(UTC)
            lines.append(f"DTSTART:{start:%Y%m%dT%H%M%SZ}")
            if activity.ends:
                end = datetime.combine(activity.day, activity.ends, zone).astimezone(UTC)
                if end > start:
                    lines.append(f"DTEND:{end:%Y%m%dT%H%M%SZ}")
        else:
            next_day = activity.day + timedelta(days=1)
            lines.extend([f"DTSTART;VALUE=DATE:{activity.day:%Y%m%d}",
                          f"DTEND;VALUE=DATE:{next_day:%Y%m%d}", "TRANSP:TRANSPARENT"])
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return b"\r\n".join(map(fold_line, lines)) + b"\r\n"



def spreadsheet_text(value):
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def activities_csv(package):
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(("Actividad", "Fecha", "Inicio", "Fin", "Zona horaria", "Prioridad",
                     "Instrucciones", "Dependencias"))
    for activity in package.activities:
        writer.writerow((
            spreadsheet_text(activity.title),
            activity.day.isoformat() if activity.day else "",
            activity.starts.isoformat() if activity.starts else "",
            activity.ends.isoformat() if activity.ends else "",
            MEXICO_CITY if activity.starts else "",
            activity.priority,
            spreadsheet_text(activity.instructions),
            spreadsheet_text("; ".join(activity.dependencies)),
        ))
    return buffer.getvalue().encode("utf-8-sig")
