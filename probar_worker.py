"""
Prueba del worker AISLADO (sin FastAPI todavia).
Verifica que el estado del job se persista bien en Redis en los dos
caminos: un job normal (termina DONE) y uno grande (queda PENDING
esperando aprobacion, y despues lo aprobamos hasta DONE).
"""
from app.observability import init_observability
init_observability()

import uuid
from app.worker import ejecutar_job, aprobar_job, leer_estado


def mostrar(job_id):
    estado = leer_estado(job_id)
    print("  status        : " + str(estado["status"]))
    print("  needs_approval: " + str(estado["needs_approval"]))
    if estado["result"]:
        # Mostramos solo el principio del resultado para no llenar la pantalla.
        print("  result        : " + str(estado["result"])[:80] + "...")
    if estado["error"]:
        print("  error         : " + str(estado["error"])[:80] + "...")


# ---------- JOB 1: normal (deberia terminar DONE) ----------
print(chr(10) + "=" * 60)
print("JOB 1: consulta normal (esperado: DONE)")
print("=" * 60)
job1 = str(uuid.uuid4())
print("job_id: " + job1)
ejecutar_job(job1, "Necesito 10 cables subterraneos 2x6 y 5 termicas 2x25. "
                   "Busca precios y calcula el total.")
mostrar(job1)


# ---------- JOB 2: grande (deberia quedar PENDING y luego DONE) ----------
print(chr(10) + "=" * 60)
print("JOB 2: consulta grande (esperado: PENDING -> aprobar -> DONE)")
print("=" * 60)
job2 = str(uuid.uuid4())
print("job_id: " + job2)
ejecutar_job(job2, "Necesito 100 cables subterraneos 2x6, 50 termicas 2x25 "
                   "y 30 tableros. Busca precios y calcula el total.")
print(chr(10) + "Despues de ejecutar (esperado PENDING con needs_approval):")
mostrar(job2)

print(chr(10) + "Ahora aprobamos el job...")
aprobar_job(job2)
print("Despues de aprobar (esperado DONE):")
mostrar(job2)

print(chr(10) + "PRUEBA TERMINADA")
