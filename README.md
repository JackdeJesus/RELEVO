# RELEVO

**Tu ausencia no tiene que detenerlo todo.**

Cuando una persona se ausenta, las tareas, los horarios y las instrucciones suelen quedar repartidos en mensajes o en la memoria. RELEVO convierte una descripción libre en un manual de transferencia y un calendario que otra persona puede consultar desde el primer día.

## Puesta en marcha

Requiere Python 3.12 y una clave de la API de Gemini. En Windows con PowerShell:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\venv\Scripts\python.exe -m streamlit run app.py
```

Si ya tienes un entorno o un archivo `.env`, reutilízalos. Configura `GEMINI_API_KEY` en `.env` y abre la dirección local que muestra Streamlit. `GEMINI_MODEL` admite otro modelo compatible con salidas JSON estructuradas. Por defecto se usa `gemini-3.1-flash-lite`, disponible en el nivel gratuito sujeto a cuota y disponibilidad del proyecto. [Precios de Gemini](https://ai.google.dev/gemini-api/docs/pricing)

## Arquitectura

```mermaid
flowchart LR
    UI["Streamlit · app.py y src/ui"] --> ORQ["Validación y coordinación · src/core"]
    ORQ --> O["Organizador"]
    O --> P["Planificador"]
    P --> V["Verificador"]
    V --> R["Productor"]
    O & P & V & R -. JSON validado .-> G["Gemini · src/services"]
    R --> E["Exportación PDF, ICS y CSV · src/services"]
    E --> UI
```

Cada etapa en `src/agents` usa una llamada propia a Gemini y recibe la descripción, el periodo y las respuestas validadas de todos sus predecesores.

| Agente | Entrega |
| --- | --- |
| Organizador | Inventario, instrucciones, prioridades y datos faltantes |
| Planificador | Actividades, horarios y dependencias |
| Verificador | Riesgos, omisiones, conflictos y pendientes |
| Productor | Resumen, responsabilidades y plan revisado |

## Uso y limitaciones

- Captura los nombres, el intervalo inclusivo de ausencia y las responsabilidades. El progreso avanza al validar cada respuesta de Gemini.
- Revisa el resumen, las prioridades y los pendientes. El plan incluye dependencias y expande las recurrencias explícitas. Marca actividades completadas en la sesión actual de Streamlit.
- Descarga el manual PDF, el calendario ICS o las actividades en CSV. Las actividades sin fecha figuran en el manual y el CSV. El ICS exporta las actividades con fecha y sin hora como recordatorios de día completo. Los horarios se convierten de `America/Mexico_City` a UTC y los eventos con hora de fin desconocida omiten `DTEND`.
- La importación directa del ICS en Outlook y Google Calendar todavía no ha sido verificada.
- Los resultados requieren revisión humana. Gemini puede omitir detalles o interpretar mal una instrucción. El formulario guarda los nombres en la sesión y envía a Gemini la descripción y las fechas. Evita incluir secretos o detalles personales en la descripción.
- La generación requiere acceso a Gemini y cuota para cuatro llamadas por paquete, más hasta dos reintentos por agente ante una respuesta incompleta o inválida. Si la generación se detiene, vuelve a enviar los mismos datos para retomar desde el agente pendiente en la misma sesión. Los resultados y el avance del checklist son temporales y se pierden al cerrar la sesión.

## Pruebas y demostración

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

La suite comprueba validaciones, coordinación, exportaciones y el formulario. Los datos sintéticos de la suite se usan únicamente en pruebas. Consulta el [guion de demostración](docs/demo.md).
