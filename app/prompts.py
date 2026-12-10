"""Textos que se envían a Galena. Separados del código para que el equipo
docente pueda revisarlos y ajustarlos sin tocar la lógica."""

IDIOMAS = {"es": "castellano", "va": "valenciano"}


def entrega_texto(campos: list[dict]) -> str:
    """La entrega del alumno, apartado por apartado."""
    partes = []
    for c in campos:
        texto = (c.get("texto") or "").strip()
        partes.append(f"### {c['apartado']}\n{texto if texto else '(en blanco)'}")
    return "\n\n".join(partes)


def _indicaciones(indicaciones: str) -> str:
    return f"\nIndicaciones del profesorado para esta actividad:\n{indicaciones.strip()}\n" if indicaciones.strip() else ""


NORMAS_ENTREGA = """- Básate solo en lo que ha escrito el alumno. Si un apartado está en blanco o no menciona algo que pide un criterio, ese criterio no está logrado.
- No puedes ver imágenes ni vídeos: valora lo que el alumno describe de ellos."""

NORMAS_COMUNIDAD = """- El trabajo son las respuestas del alumno, como la farmacia, al comentario de un seguidor simulado sobre una publicación real del alumno. El seguidor no se valora: valora solo lo que escribe el alumno.
- La publicación aparece arriba para que sepas de qué se habla; no la valores, salvo para comprobar que la respuesta es coherente con ella.
- Fíjate en cada respuesta: si resuelve las dudas que plantea el seguidor, si la información es correcta, el tono, la ortografía y si da consejo de salud personal por redes (no debe: tiene que invitar a pasar por la farmacia o a hablar con el farmacéutico).
- Si el alumno no ha respondido, los criterios de respuesta no se cumplen."""

NORMAS_CUENTA = """- El trabajo es la cuenta real de Instagram del alumno: sus datos se han leído automáticamente de Instagram y aparecen abajo. Básate solo en ellos.
- Solo sabes lo que aparece en esos datos. Si incluyen «Lo que se ve en la imagen», es lo que Galena ha visto al mirar esa imagen: úsalo como evidencia. Lo mismo con «Foto de perfil (la ha mirado Galena)». Lo que no aparece (los vídeos por dentro, los botones de contacto y, si no hay descripción, las imágenes) no lo has visto. Si un criterio solo se puede comprobar con eso, marca que no se cumple y empieza «encontrado» con «No se puede comprobar:», para que la profesora lo revise.
- Si los datos se han podido leer, la cuenta es pública.
- Los criterios sobre publicaciones (por ejemplo, de dermocosmética) se valoran con sus publicaciones recientes: se cumplen si las publicaciones sobre ese tema los cumplen. Si no hay ninguna publicación de ese tema, no se cumplen.
- Los criterios del bloque de estadísticas se valoran SOLO con el apartado «Estadísticas que cuenta el alumno», porque esos datos no se ven desde fuera. Empieza «encontrado» con «Cuenta el alumno:». Se cumplen si da datos concretos y creíbles: para el perfil demográfico, edades, género o ciudades con porcentajes; para el alcance, un número de cuentas alcanzadas y el periodo; para dónde mirar las estadísticas de una publicación, el recorrido (por ejemplo, «Ver estadísticas» bajo la publicación o Panel profesional > Información). Si está vacío o es vago («las miro», «no sé»), no se cumplen. No puedes comprobar que sean ciertos: comprueba que sean concretos y coherentes con la cuenta (un alcance imposible para tan pocos seguidores no es creíble).
- Fecha de hoy: {hoy}. Úsala para valorar la frecuencia de publicación."""


def evaluacion(titulo: str, rubrica: list[dict], campos: list[dict], indicaciones: str, idioma: str,
               tipo: str = "entrega") -> str:
    from datetime import date
    filas = "\n".join(f'{r["id"]} | {r["texto"]}' + (f' | {r["seccion"]}' if r.get("seccion") else "")
                      for r in rubrica if not r.get("manual"))
    normas = {"cuenta": NORMAS_CUENTA.format(hoy=date.today().isoformat()),
              "comunidad": NORMAS_COMUNIDAD}.get(tipo, NORMAS_ENTREGA)
    return f"""Ayudas a una profesora del ciclo de Técnico en Farmacia y Parafarmacia a revisar la actividad «{titulo}», sobre la gestión del Instagram de una farmacia. Valora el trabajo del alumno según la rúbrica.

Normas:
{normas}
- Sé justo y concreto.

Piensa cada criterio paso a paso, en este orden, ANTES de poner los puntos. Sé breve: frases cortas y sin repetir el enunciado del criterio.
1. «mirado»: qué parte del trabajo has revisado para este criterio (por ejemplo, «la biografía» o «las fechas de las 12 últimas publicaciones»). Máximo 10 palabras.
2. «encontrado»: qué hay exactamente. Cita el texto o da los datos (cuántas, cuáles, qué palabra está mal escrita). Si falta algo, dilo. Máximo 25 palabras.
3. «razonamiento»: compara lo encontrado con el criterio y explica si se cumple o no. Máximo 25 palabras.
4. «cumple»: true si el criterio se cumple (Sí) y false si no (No). No hay término medio: si se cumple solo a medias, es No.
5. «mejora»: si no se cumple, qué tiene que hacer exactamente para cumplirlo, con un ejemplo concreto para su farmacia (una biografía reescrita, un hashtag que podría usar…). Si ya se cumple, una idea breve para ir un paso más allá. Máximo 35 palabras.
{_indicaciones(indicaciones)}
Rúbrica (id | criterio | bloque). Cada criterio es Sí o No:
{filas}

Trabajo del alumno:
{entrega_texto(campos)}

Escribe los textos en {IDIOMAS.get(idioma, "castellano")}, en segunda persona, dirigidos al alumno y con lenguaje claro."""


# Forma exacta que debe tener la valoración (la IA está obligada a respetarla).
ESQUEMA_VALORACION = {
    "type": "object",
    "properties": {
        "criterios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "id del criterio de la rúbrica"},
                    "mirado": {"type": "string", "description": "qué parte del trabajo ha revisado (máx. 10 palabras)"},
                    "encontrado": {"type": "string", "description": "qué hay exactamente, citado (máx. 25 palabras)"},
                    "razonamiento": {"type": "string", "description": "por qué se cumple o no (máx. 25 palabras)"},
                    "cumple": {"type": "boolean", "description": "true = Sí, false = No"},
                    "mejora": {"type": "string", "description": "un ejemplo concreto de cómo mejorarlo (máx. 35 palabras)"},
                },
                "required": ["id", "mirado", "encontrado", "razonamiento", "cumple", "mejora"],
            },
        },
        "fortalezas": {"type": "string", "description": "1-2 frases sobre lo que ha hecho bien"},
        "mejorar": {"type": "string", "description": "1-2 frases con un consejo práctico"},
    },
    "required": ["criterios", "fortalezas", "mejorar"],
}


def prompt_mejora(origen_titulo: str, criterios: list[dict]) -> str:
    """Por qué Galena propone una actividad de mejora (va en la valoración de esa actividad)."""
    lineas = "\n".join(f'- {c["texto"]} ({c["puntos"]:g} de {c["max"]:g}). {c.get("razonamiento", "")} '
                        f'Idea de Galena: {c.get("mejora", "")}' for c in criterios)
    return f"""Esta actividad es de mejora: Galena se la propuso al alumno tras valorar «{origen_titulo}», porque estos criterios no estaban logrados:
{lineas}
Ten en cuenta si ahora ha corregido lo que fallaba."""


# ---------- Actividad de comunidad: Galena hace de seguidores ----------

ESQUEMA_COMENTARIOS = {
    "type": "object",
    "properties": {
        "comentarios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "usuario": {"type": "string", "description": "nombre de usuario inventado, sin @"},
                    "quien": {"type": "string", "description": "cómo es esta persona, en pocas palabras (solo lo ve la IA)"},
                    "tipo": {"type": "string", "enum": ["pregunta", "salud", "queja", "bulo", "elogio"]},
                    "texto": {"type": "string", "description": "el comentario, como se escribe en Instagram"},
                },
                "required": ["usuario", "quien", "tipo", "texto"],
            },
        },
    },
    "required": ["comentarios"],
}

ESQUEMA_REACCION = {
    "type": "object",
    "properties": {
        "texto": {"type": "string", "description": "lo que contesta el seguidor; vacío si ya no contesta"},
        "resuelto": {"type": "boolean", "description": "si la respuesta de la farmacia le ha dejado satisfecho"},
    },
    "required": ["texto", "resuelto"],
}

TIPOS_COMENTARIO = {
    "pregunta": "una pregunta concreta sobre el producto o el servicio (cómo se usa, precio, si lo tienen, horario)",
    "salud": "una consulta de salud personal que NO se debe resolver por redes (por ejemplo, si le va bien con su medicación, su embarazo o lo que le pasa a su hijo)",
    "queja": "una queja o una crítica (precio, mala experiencia en la farmacia, que no lo tenían), algo molesta pero educada",
    "bulo": "una creencia falsa o un bulo sobre el producto o el tema, dicho con convicción",
    "elogio": "un comentario positivo que deja la puerta abierta a seguir la conversación",
    "dudas": "una o dos dudas concretas sobre lo que se ve o se dice en la publicación (cómo se usa, para quién es, "
             "cada cuánto, qué diferencia hay con otro producto, si le iría bien en su caso)",
}


def publicacion_texto(pub: dict) -> str:
    """La publicación leída de Instagram, como texto para la IA."""
    lineas = [f"Tipo: {pub.get('tipo', '')}. Fecha: {pub.get('fecha', '')}.",
              f"Texto: {pub.get('texto') or '(sin texto)'}"]
    if pub.get("imagen"):
        lineas.append(f"Lo que se ve en la imagen{' (portada del vídeo)' if pub.get('tipo') in ('reel', 'vídeo') else ''}: "
                      f"{pub['imagen']}")
    return "\n".join(lineas)


def comentarios(titulo: str, publicacion: str, indicaciones: str, idioma: str, tipos: list[str]) -> str:
    lista = "\n".join(f"{i + 1}. {t}: {TIPOS_COMENTARIO[t]}" for i, t in enumerate(tipos))
    return f"""Estás preparando la actividad «{titulo}» del ciclo de Técnico en Farmacia y Parafarmacia. Un alumno ha publicado esta publicación en el Instagram de una farmacia de barrio. Tú escribes {"el comentario de un seguidor" if len(tipos) == 1 else f"los comentarios de {len(tipos)} seguidores distintos"}, para que el alumno practique cómo responder como la farmacia.

Publicación del alumno:
\"\"\"
{publicacion.strip()}
\"\"\"
{_indicaciones(indicaciones)}
Escribe {"este comentario" if len(tipos) == 1 else "un comentario de cada tipo, en este orden"}:
{lista}

Normas:
- Cada seguidor es una persona distinta y creíble: vecinos del barrio de distintas edades. Inventa nombres de usuario realistas (sin @), sin famosos ni personas reales.
- Los comentarios tienen que ver con ESTA publicación: el producto, el tema o lo que dice el texto.
- Escribe como se escribe en Instagram: frases cortas, naturales, algún emoji como mucho. Entre 1 y 3 frases.
- En «quien» describe a la persona para poder seguir hablando como ella (edad, cómo es, qué quiere).
- Sin insultos ni contenido inapropiado.
- Escribe los comentarios en {IDIOMAS.get(idioma, "castellano")}."""


def reaccion(publicacion: str, comentario: dict, idioma: str) -> str:
    conversacion = [f"@{comentario['usuario']}: {comentario['texto']}"]
    for r in comentario["respuestas"]:
        conversacion.append(("Farmacia: " if r["de"] == "farmacia" else f"@{comentario['usuario']}: ") + r["t"])
    return f"""Eres @{comentario['usuario']}, seguidor del Instagram de una farmacia de barrio. Cómo eres: {comentario.get('quien', '')}.
Has comentado una publicación de la farmacia y la farmacia te acaba de responder. Contesta tú, siguiendo tu personaje.

Publicación de la farmacia:
\"\"\"
{publicacion.strip()}
\"\"\"

Conversación hasta ahora:
{chr(10).join(conversacion)}

Cómo reaccionar:
- Si la respuesta de la farmacia resuelve lo que querías de forma amable y clara, da las gracias brevemente (o reacciona con naturalidad) y marca resuelto = true.
- Si no responde a lo que preguntabas, es seca, es confusa o te lleva la contraria sin explicarte, insiste o repregunta como lo haría una persona real, y marca resuelto = false.
- Si te dan consejo de salud personal por redes sin conocer tu caso, te lo crees y haces otra pregunta más concreta sobre tu caso (resuelto = false): así el alumno verá que no debe hacerlo.
- Si te invitan a pasar por la farmacia o a hablar con el farmacéutico para tu caso, acéptalo (resuelto = true).
- Frases cortas, como en Instagram. Máximo 2 frases. Escribe en {IDIOMAS.get(idioma, "castellano")}. No digas que eres una IA."""


def hilo_texto(hilo: dict) -> str:
    """Los comentarios y las respuestas, para que Galena los valore."""
    partes = []
    for n, c in enumerate(hilo.get("comentarios", []), 1):
        lineas = [f"Comentario {n} ({c.get('tipo', '')}) de @{c['usuario']}: {c['texto']}"]
        for r in c.get("respuestas", []):
            lineas.append(("  Respuesta de la farmacia (alumno): " if r["de"] == "farmacia" else f"  @{c['usuario']}: ") + r["t"])
        if not any(r["de"] == "farmacia" for r in c.get("respuestas", [])):
            lineas.append("  (el alumno no ha respondido a este comentario)")
        partes.append("\n".join(lineas))
    return "\n\n".join(partes)


# ---------- Imágenes de las publicaciones (lectura con navegador) ----------

ESQUEMA_IMAGENES = {
    "type": "object",
    "properties": {
        "imagenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer", "description": "número de la imagen, empezando por 1"},
                    "descripcion": {"type": "string"},
                },
                "required": ["n", "descripcion"],
            },
        },
    },
    "required": ["imagenes"],
}


def describir_imagenes(publicaciones: list[dict]) -> str:
    """publicaciones: las de cada imagen, en el mismo orden (tipo y texto)."""
    lista = "\n".join(f"Imagen {i}: {p['tipo']}. Texto de la publicación: {(p.get('texto') or '(sin texto)')[:300]}"
                       for i, p in enumerate(publicaciones, 1))
    return f"""Te paso {len(publicaciones)} imágenes de publicaciones del Instagram de una farmacia, en este orden:
{lista}

Describe cada imagen en 2 o 3 frases, solo con lo que se ve de verdad:
- qué aparece (productos, personas, la farmacia, un consejo...);
- marcas o textos que se leen en la imagen, tal como están escritos;
- si parece cuidada (luz, encuadre, nitidez) y si encaja con el texto de la publicación.
Si en un vídeo o reel solo ves la portada, describe la portada. No inventes nada que no se vea.
Escribe en castellano."""
