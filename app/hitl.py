"""
Logica Human-in-the-Loop (HITL).

En esta implementacion, el HITL vive integrado en el grafo
(app/graph.py):
  - El nodo `aprobacion_humana_node` usa `interrupt()` para pausar la
    ejecucion cuando el monto supera UMBRAL_APROBACION.
  - La reanudacion se hace con `Command(resume=True)` desde el worker
    (app/worker.py, funcion `aprobar_job`), disparada por el endpoint
    POST /tasks/{id}/approve (app/main.py).

Se deja este modulo como referencia de donde encontrar la logica HITL.
"""
