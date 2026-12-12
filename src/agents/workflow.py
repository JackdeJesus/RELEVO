from src.core.models import Inventory, Package, Review, Schedule

STAGES = (
    ("Organizador", Inventory,
     "Extrae responsabilidades, instrucciones y prioridades. Registra los datos que faltan."),
    ("Planificador", Schedule,
     "Convierte las responsabilidades en actividades. Expande recurrencias explícitas dentro "
     "del periodo inclusivo, incluyendo el primer día si coincide. Incluye una actividad "
     "por ocurrencia y aplica a todas ellas las mismas horas explícitas de la regla, "
     "salvo que el usuario indique una excepción. Mantén también las actividades sin "
     "fecha. Usa null en day, starts y ends para los datos desconocidos. "
     "Cada actividad representa un solo día. Para un turno explícito que cruza medianoche, "
     "conserva la hora de inicio, usa null en ends y describe la fecha y hora de cierre "
     "en instrucciones. Si falta el inicio, registra cualquier hora final conocida "
     "en instrucciones y usa null en ends. Conserva dependencias y no supongas datos."),
    ("Verificador", Review,
     "Busca omisiones, conflictos, riesgos, dependencias e instrucciones ambiguas. "
     "Indica qué debe confirmarse antes de actuar."),
    ("Productor", Package,
     "Integra las responsabilidades, actividades y hallazgos de los demás agentes. "
     "Copia cada actividad del Planificador con sus campos de fecha y hora. "
     "Conserva los pendientes que sigan abiertos. Resume el relevo sin completar "
     "huecos con suposiciones."),
)
