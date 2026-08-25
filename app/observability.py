"""
Observabilidad con LangSmith.
LangSmith se activa automaticamente por variables de entorno:
  - LANGSMITH_TRACING=true
  - LANGSMITH_API_KEY=...
  - LANGSMITH_PROJECT=...  (opcional, agrupa las trazas)
Con esas variables cargadas, LangChain/LangGraph envia las trazas de
cada nodo y cada llamada al modelo al dashboard, sin tocar el codigo
del grafo. Este modulo solo se asegura de cargarlas y de dejar un log
de confirmacion.
"""
import os
from dotenv import load_dotenv

load_dotenv()


def init_observability() -> bool:
    """
    Confirma que el tracing de LangSmith este configurado.
    Devuelve True si esta activo, False si falta algo.
    """
    tracing = os.environ.get("LANGSMITH_TRACING", "").lower() == "true"
    tiene_key = bool(os.environ.get("LANGSMITH_API_KEY"))
    proyecto = os.environ.get("LANGSMITH_PROJECT", "default")

    if tracing and tiene_key:
        print("[OBSERVABILITY] LangSmith ACTIVO. Proyecto: " + proyecto)
        return True

    print("[OBSERVABILITY] LangSmith NO esta activo (falta TRACING o API_KEY).")
    return False
