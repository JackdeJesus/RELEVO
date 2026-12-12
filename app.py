from datetime import date, timedelta
from uuid import uuid4

import streamlit as st
from pydantic import ValidationError

from src.core.config import gemini_settings
from src.core.models import Request
from src.core.orchestrator import prepare_relay
from src.services.exports import calendar_ics, manual_pdf
from src.services.gemini import GenerationError, gemini_generator
from src.ui.components import hero, show_package, steps

st.set_page_config(page_title="RELEVO", page_icon="🌿", layout="wide")
hero()
navigation = st.empty()
steps(navigation, 3 if "relay" in st.session_state else 1)

with st.form("relay-form"):
    st.subheader("Crear relevo")
    left, right = st.columns(2)
    owner = left.text_input("Tu nombre", max_chars=100)
    delegate = right.text_input("Nombre de quien te cubre", max_chars=100)
    start = left.date_input("Primer día de ausencia", format="DD/MM/YYYY")
    end = right.date_input("Último día de ausencia", value=date.today() + timedelta(days=1), format="DD/MM/YYYY")
    description = st.text_area(
        "¿Qué queda a cargo de tu relevo?", max_chars=6000, height=155,
        placeholder="Describe las tareas, horarios, prioridades y qué hacer si surge un problema.",
    )
    st.caption("La descripción se procesa con Gemini. Evita incluir contraseñas o datos personales innecesarios.")
    submitted = st.form_submit_button("Generar paquete de relevo", type="primary")

if submitted:
    try:
        request = Request(owner=owner, delegate=delegate, start=start, end=end, description=description)
    except ValidationError:
        if not all(value.strip() for value in (owner, delegate, description)):
            st.error("Completa ambos nombres y la descripción de responsabilidades.")
        elif end < start:
            st.error("El último día de ausencia debe ser igual o posterior al primero.")
        else:
            st.error("Revisa las fechas y los campos del formulario.")
    else:
        steps(navigation, 2)
        with st.status("Agentes trabajando", expanded=True) as status:
            bar = st.progress(0)

            def advance(index, agent, finished):
                if finished:
                    bar.progress(index * 25)
                    st.text(f"✓ {agent} completó su revisión.")
                else:
                    status.update(label=f"{agent} en curso · {index} de 4")

            try:
                key, model = gemini_settings()
                checkpoint = st.session_state.get("relay_checkpoint")
                if checkpoint is None or checkpoint[:2] != (request, model):
                    checkpoint = (request, model, {})
                    st.session_state["relay_checkpoint"] = checkpoint
                with gemini_generator(key, model) as generate:
                    package = prepare_relay(request, generate, advance, checkpoint[2])
                pdf = manual_pdf(request, package)
                calendar = calendar_ics(request, package)
            except GenerationError as error:
                status.update(label="Generación detenida", state="error")
                st.error(str(error))
                if st.session_state.get("relay_checkpoint", (None, None, {}))[2]:
                    st.caption("Vuelve a generar con los mismos datos para continuar desde el agente pendiente.")
            except Exception:
                status.update(label="Generación detenida", state="error")
                st.error("Ocurrió un error al preparar el paquete. Intenta generarlo de nuevo.")
            else:
                st.session_state["relay"] = (request, package, pdf, calendar, uuid4().hex)
                st.session_state.pop("relay_checkpoint", None)
                status.update(label="Paquete listo", state="complete", expanded=False)
        steps(navigation, 3 if "relay" in st.session_state else 1)
        if status.state == "error" and "relay" in st.session_state:
            st.info("El paquete anterior sigue disponible abajo.")

if "relay" in st.session_state:
    show_package(*st.session_state["relay"])
