"""
Worker: corre el grafo en segundo plano y persiste el estado del job
en Redis. Aca vive la logica de PENDING/RUNNING/DONE/FAILED.

Usa Redis de dos formas:
- Estado del job: clave "job:{id}" con un JSON (SET/GET plano).
- Checkpointer del grafo: RedisSaver (con RediSearch), para que el
  HITL pueda pausar y reanudar.
"""
import json
import os
import traceback

import redis
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.redis import RedisSaver
from langgraph.types import Command

from app.graph import construir_grafo

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379")

# Cliente Redis "plano" para guardar el estado de los jobs.
# decode_responses=True hace que lea/escriba strings (no bytes).
r = redis.from_url(REDIS_URL, decode_responses=True)


# ---------- Manejo del estado del job en Redis ----------

def _clave(job_id: str) -> str:
    return "job:" + job_id


def guardar_estado(job_id: str, status: str, result=None, error=None,
                   needs_approval=False):
    """Guarda (o actualiza) el estado del job en Redis como JSON."""
    data = {
        "job_id": job_id,
        "status": status,          # PENDING / RUNNING / DONE / FAILED
        "result": result,
        "error": error,
        "needs_approval": needs_approval,
    }
    r.set(_clave(job_id), json.dumps(data))


def leer_estado(job_id: str):
    """Lee el estado del job desde Redis. Devuelve un dict o None."""
    crudo = r.get(_clave(job_id))
    if crudo is None:
        return None
    return json.loads(crudo)


# ---------- Ejecucion del grafo ----------

def ejecutar_job(job_id: str, consulta: str):
    """
    Corre el grafo para una consulta. Actualiza el estado en Redis en
    cada fase. Si el grafo se pausa por el HITL, deja el job en estado
    PENDING con needs_approval=True. Si algo explota, marca FAILED.
    """
    try:
        guardar_estado(job_id, "RUNNING")

        with RedisSaver.from_conn_string(REDIS_URL) as checkpointer:
            checkpointer.setup()
            app = construir_grafo(checkpointer)

            config = {"configurable": {"thread_id": job_id}}
            estado = {
                "messages": [HumanMessage(content=consulta)],
                "next_agent": "",
                "monto_total": 0.0,
                "aprobado": False,
            }

            resultado = app.invoke(estado, config)

            # Si el grafo se interrumpio, quedo esperando aprobacion.
            if "__interrupt__" in resultado:
                info = resultado["__interrupt__"][0].value
                guardar_estado(
                    job_id,
                    "PENDING",
                    result="Esperando aprobacion humana. Monto: "
                           + str(info.get("monto_total")),
                    needs_approval=True,
                )
                print("[WORKER] job " + job_id + " PAUSADO (espera aprobacion)")
                return

            # Termino normal.
            respuesta = resultado["messages"][-1].content
            guardar_estado(job_id, "DONE", result=respuesta)
            print("[WORKER] job " + job_id + " DONE")

    except Exception as e:
        # Error comun a evitar: si el agente falla, hay que capturarlo y
        # marcar FAILED, no dejar al cliente esperando para siempre.
        detalle = str(e) + chr(10) + traceback.format_exc()
        guardar_estado(job_id, "FAILED", error=detalle)
        print("[WORKER] job " + job_id + " FAILED: " + str(e))


def aprobar_job(job_id: str):
    """
    Reanuda un job que quedo pausado esperando aprobacion humana.
    Retoma el grafo desde el checkpoint con Command(resume=True).
    """
    try:
        guardar_estado(job_id, "RUNNING", needs_approval=False)

        with RedisSaver.from_conn_string(REDIS_URL) as checkpointer:
            checkpointer.setup()
            app = construir_grafo(checkpointer)

            config = {"configurable": {"thread_id": job_id}}
            resultado = app.invoke(Command(resume=True), config)

            respuesta = resultado["messages"][-1].content
            guardar_estado(job_id, "DONE", result=respuesta)
            print("[WORKER] job " + job_id + " APROBADO y DONE")

    except Exception as e:
        detalle = str(e) + chr(10) + traceback.format_exc()
        guardar_estado(job_id, "FAILED", error=detalle)
        print("[WORKER] job " + job_id + " FAILED al aprobar: " + str(e))
