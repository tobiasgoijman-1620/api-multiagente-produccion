"""
API FastAPI que expone el orquestador multi-agente.
Endpoints asincronos: reciben el pedido, lo encolan en segundo plano
y devuelven un job_id sin bloquear el event loop. El estado se consulta
por separado (patron de polling), leyendo desde Redis.
"""
from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
import uuid

from app.observability import init_observability
from app.worker import ejecutar_job, aprobar_job, leer_estado, guardar_estado

# Activa LangSmith al levantar la API.
init_observability()

app = FastAPI(title="Orquestador Multi-Agente - Pre-entrega 7")


# ---------- Esquemas de entrada/salida (Pydantic) ----------

class TaskRequest(BaseModel):
    consulta: str


class TaskResponse(BaseModel):
    job_id: str
    status: str


# ---------- Endpoints ----------

@app.get("/")
def health():
    """Health check: confirma que la API esta viva."""
    return {"status": "ok", "servicio": "orquestador multi-agente"}


@app.post("/tasks", response_model=TaskResponse)
def crear_task(pedido: TaskRequest, background: BackgroundTasks):
    """
    Recibe una consulta, crea el job y lo lanza en segundo plano.
    Devuelve el job_id INMEDIATAMENTE, sin esperar a que el grafo
    termine (no bloquea el event loop).
    """
    job_id = str(uuid.uuid4())

    # Marca el job como PENDING antes de encolarlo.
    guardar_estado(job_id, "PENDING")

    # Agenda el trabajo pesado para despues de responder.
    # FastAPI corre esto en un threadpool, sin trabar el event loop.
    background.add_task(ejecutar_job, job_id, pedido.consulta)

    return TaskResponse(job_id=job_id, status="PENDING")


@app.get("/tasks/{job_id}")
def consultar_task(job_id: str):
    """
    Devuelve el estado actual del job (lee de Redis, no bloquea).
    El cliente llama a este endpoint periodicamente (polling).
    """
    estado = leer_estado(job_id)
    if estado is None:
        raise HTTPException(status_code=404, detail="job no encontrado")
    return estado


@app.post("/tasks/{job_id}/approve")
def aprobar_task(job_id: str, background: BackgroundTasks):
    """
    Aprueba un job que quedo pausado por el HITL. Reanuda el grafo en
    segundo plano desde el checkpoint guardado en Redis.
    """
    estado = leer_estado(job_id)
    if estado is None:
        raise HTTPException(status_code=404, detail="job no encontrado")

    if not estado.get("needs_approval"):
        raise HTTPException(
            status_code=400,
            detail="este job no esta esperando aprobacion",
        )

    background.add_task(aprobar_job, job_id)
    return {"job_id": job_id, "status": "RUNNING", "mensaje": "aprobacion recibida"}
