import streamlit as st

from src.core.config import ROOT
from src.services.exports import activities_csv, describe_activity


def hero():
    css = (ROOT / "assets/relevo.css").read_text(encoding="utf-8")
    st.html(f"<style>{css}</style>")
    st.html("""
      <header class="relevo-hero">
        <div class="relevo-mark">RELEVO</div>
        <h1>Tu ausencia no tiene que detenerlo todo.</h1>
        <p>Prepara un manual y un calendario para quien te cubra durante tu ausencia.</p>
      </header>
    """)


def steps(slot, active):
    labels = ["Crear relevo", "Agentes trabajando", "Paquete de relevo terminado"]
    items = []
    for index, label in enumerate(labels, start=1):
        attrs = ' class="current" aria-current="step"' if active == index else ""
        items.append(f"<span{attrs}>{index} · {label}</span>")
    slot.html('<nav class="relevo-steps" aria-label="Etapas">' + "".join(items) + "</nav>")


def show_package(request, package, pdf, calendar, run_id):
    st.header("Tu paquete de relevo")
    st.text(f"{request.owner} → {request.delegate} · {request.start:%d/%m/%Y} al {request.end:%d/%m/%Y}")
    with st.container(border=True):
        st.subheader("Resumen")
        st.text(package.summary)
        columns = st.columns(3)
        columns[0].download_button("Descargar manual PDF", pdf, "manual-relevo.pdf", "application/pdf")
        columns[1].download_button(
            "Descargar calendario ICS", calendar, "calendario-relevo.ics", "text/calendar",
            disabled=not any(activity.day for activity in package.activities),
        )
        columns[2].download_button(
            "Descargar actividades CSV", activities_csv(package), "actividades-relevo.csv",
            "text/csv; charset=utf-8", disabled=not package.activities,
        )
        if any(activity.day is None for activity in package.activities):
            st.caption("Las actividades sin fecha están disponibles en el manual y el CSV.")
        if any(activity.day and activity.starts is None for activity in package.activities):
            st.caption("Las actividades con fecha y sin hora figuran como recordatorios de día completo.")

    responsibilities, activities, alerts = st.tabs(["Responsabilidades", "Actividades", "Advertencias y pendientes"])
    with responsibilities:
        if not package.responsibilities:
            st.info("No se identificaron responsabilidades.")
        for item in package.responsibilities:
            with st.container(border=True):
                st.text(item.title)
                st.caption(f"Prioridad {item.priority.lower()}")
                st.text(item.instructions)
    with activities:
        if not package.activities:
            st.info("No se identificaron actividades.")
        for idx, activity in enumerate(package.activities):
            with st.expander(f"{activity.title} · Prioridad {activity.priority.lower()}"):
                st.text(describe_activity(activity))
                st.text(activity.instructions)
                if activity.dependencies:
                    st.text("Depende de " + ", ".join(activity.dependencies))
                st.checkbox("Marcar como completada", key=f"activity-{run_id}-{idx}")
    with alerts:
        if not (package.warnings or package.pending):
            st.info("Los agentes no detectaron advertencias ni pendientes.")
        if package.warnings:
            st.subheader("Advertencias")
            for warning in package.warnings:
                st.text("• " + warning)
        if package.pending:
            st.subheader("Pendientes de confirmar")
            for pending in package.pending:
                st.text("• " + pending)
