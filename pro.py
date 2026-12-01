import csv
import json
import os
import re
import urllib.error
import urllib.request

# ---------------- Configuración ----------------
PROVEEDOR = "gemini"            # "gemini" u "openai"
MODELO_OPENAI = "gpt-4o-mini"   # cámbialo si tu cuenta usa otro modelo
MODELO_GEMINI = "gemini-2.0-flash"
MAX_LARGO_PREGUNTA = 150        # más largo = "demasiado complejo"
MAX_LARGO_RESPUESTA = 250
CANTIDAD_FICHAS = 8


# ---------------- 1) Entrada del usuario ----------------
def pedir_texto() -> str:
    print("Escribe un tema o pega tu apunte. Termina con una línea vacía:")
    lineas = []
    while True:
        try:
            linea = input()
        except EOFError:
            break
        if linea.strip() == "":
            break
        lineas.append(linea)
    return "\n".join(lineas).strip()


# ---------------- 2) Prompt con estructura clara ----------------
def construir_prompt(texto: str) -> str:
    return (
        "Extrae los conceptos clave del siguiente tema o apunte y crea "
        f"hasta {CANTIDAD_FICHAS} fichas de repaso.\n"
        "Responde SOLO con JSON válido, sin texto extra, con esta forma:\n"
        '{"fichas": [{"pregunta": "...", "respuesta": "..."}]}\n'
        "Preguntas claras y cortas; respuestas breves (1 o 2 frases).\n\n"
        f"TEXTO:\n{texto}"
    )


# ---------------- 3) Llamada a la API ----------------
def _post_json(url: str, cuerpo: dict, cabeceras: dict) -> dict:
    datos = json.dumps(cuerpo).encode("utf-8")
    req = urllib.request.Request(
        url, data=datos, headers=cabeceras, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detalle = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Error HTTP {e.code} de la API: {detalle}") from e


def consultar_ia(prompt: str) -> str:
    """Devuelve el texto JSON de la IA (o un ejemplo si no hay clave)."""
    proveedor = PROVEEDOR.strip().lower()

    if proveedor == "openai" and os.getenv("OPENAI_API_KEY"):
        r = _post_json(
            "https://api.openai.com/v1/chat/completions",
            {
                "model": MODELO_OPENAI,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
            },
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
            },
        )
        return r["choices"][0]["message"]["content"]

    if proveedor == "gemini" and os.getenv("GEMINI_API_KEY"):
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{MODELO_GEMINI}:generateContent"
        )
        r = _post_json(
            url,
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            },
            {
                "Content-Type": "application/json",
                "x-goog-api-key": os.environ["GEMINI_API_KEY"],
            },
        )
        return r["candidates"][0]["content"]["parts"][0]["text"]

    print("(Sin clave de API configurada: usando respuesta de ejemplo)")
    return json.dumps(
        {
            "fichas": [
                {
                    "pregunta": "¿Qué es la fotosíntesis?",
                    "respuesta": (
                        "Proceso por el que las plantas convierten luz, "
                        "agua y CO2 en glucosa y oxígeno."
                    ),
                },
                {
                    "pregunta": "¿Dónde ocurre la fotosíntesis?",
                    "respuesta": "En los cloroplastos.",
                },
                {
                    "pregunta": "¿DÓNDE OCURRE LA FOTOSÍNTESIS?",
                    "respuesta": "Repetida a propósito.",
                },
                {
                    "pregunta": (
                        "Explica detalladamente todas las reacciones "
                        "bioquímicas, enzimáticas y energéticas que "
                        "ocurren tanto en la fase luminosa como en el "
                        "ciclo de Calvin durante la fotosíntesis."
                    ),
                    "respuesta": "Demasiado compleja.",
                },
                {
                    "pregunta": "¿Qué pigmento absorbe la luz?",
                    "respuesta": "La clorofila.",
                },
            ]
        }
    )


# ---------------- 4) Bucle for + if/else ----------------
def normalizar(texto: str) -> str:
    limpio = texto.lower().replace("¿", "").replace("?", "")
    return " ".join(limpio.split())


def filtrar_fichas(fichas_crudas: list) -> tuple[list, list]:
    validas, descartadas = [], []
    vistas = set()

    if not isinstance(fichas_crudas, list):
        raise ValueError("El formato de 'fichas' no es una lista válida.")

    for ficha in fichas_crudas:
        if not isinstance(ficha, dict):
            descartadas.append((str(ficha)[:50], "formato inválido"))
            continue

        pregunta = str(ficha.get("pregunta") or "").strip()
        respuesta = str(ficha.get("respuesta") or "").strip()
        clave = normalizar(pregunta)

        largo_ok = (
            len(pregunta) <= MAX_LARGO_PREGUNTA
            and len(respuesta) <= MAX_LARGO_RESPUESTA
        )

        if not pregunta or not respuesta:
            descartadas.append((pregunta or "(vacía)", "incompleta"))
        elif clave in vistas:
            descartadas.append((pregunta, "duplicada"))
        elif not largo_ok:
            descartadas.append((pregunta[:50] + "...", "demasiado compleja"))
        else:
            vistas.add(clave)
            validas.append({"pregunta": pregunta, "respuesta": respuesta})

    return validas, descartadas


# ---------------- 5) Guardado estructurado ----------------
def guardar(fichas: list) -> None:
    with open("fichas.json", "w", encoding="utf-8") as f:
        json.dump(fichas, f, ensure_ascii=False, indent=2)
    with open("fichas.csv", "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=["pregunta", "respuesta"])
        escritor.writeheader()
        escritor.writerows(fichas)


def extraer_fichas(respuesta_raw: str) -> list:
    coincidencia = re.search(r"\{.*\}", respuesta_raw, re.DOTALL)
    texto_json = (
        coincidencia.group(0) if coincidencia else respuesta_raw.strip()
    )
    datos = json.loads(texto_json)

    if isinstance(datos, list):
        return datos
    if isinstance(datos, dict) and "fichas" in datos:
        return datos["fichas"]
    raise KeyError("La respuesta JSON no contiene la clave 'fichas'.")


def main() -> None:
    texto = pedir_texto()
    if not texto:
        print("No ingresaste ningún texto.")
        return

    try:
        respuesta = consultar_ia(construir_prompt(texto))
        fichas_crudas = extraer_fichas(respuesta)
    except Exception as error:
        print(f"No se pudieron obtener las fichas: {error}")
        return

    validas, descartadas = filtrar_fichas(fichas_crudas)

    for i, ficha in enumerate(validas, start=1):
        print(
            f"\n--- Ficha {i} ---\n"
            f"P: {ficha['pregunta']}\n"
            f"R: {ficha['respuesta']}"
        )

    for pregunta, motivo in descartadas:
        print(f"\nDescartada ({motivo}): {pregunta}")

    if not validas:
        print("\nNo quedó ninguna ficha válida para guardar.")
        return

    guardar(validas)
    print(f"\n{len(validas)} fichas guardadas en fichas.json y fichas.csv")


if __name__ == "__main__":
    main()
