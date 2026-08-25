"""
Prueba de carga sencilla: dispara 5 peticiones CONCURRENTES contra la
API y mide cuanto tarda en aceptarlas. Como la API es asincrona, deberia
devolver los 5 job_id casi instantaneamente (no espera a que los grafos
terminen). Despues hace polling hasta que todos terminen.
"""
import time
import httpx
import asyncio

API = "http://127.0.0.1:8000"

CONSULTAS = [
    "Necesito 10 cables subterraneos 2x6. Busca precio y calcula el total.",
    "Necesito 5 termicas 2x25. Busca precio y calcula el total.",
    "Necesito 20 cables subterraneos 2x6 y 10 termicas. Calcula el total.",
    "Necesito 8 termicas 2x25 y 15 cables 2x6. Busca precios y total.",
    "Necesito 12 cables subterraneos 2x6. Precio y total por favor.",
]


async def crear_job(client, consulta):
    """Crea un job y devuelve su job_id."""
    resp = await client.post(API + "/tasks", json={"consulta": consulta})
    return resp.json()["job_id"]


async def esperar_job(client, job_id):
    """Hace polling hasta que el job termine (DONE o FAILED)."""
    while True:
        resp = await client.get(API + "/tasks/" + job_id)
        estado = resp.json()
        if estado["status"] in ("DONE", "FAILED"):
            return job_id, estado["status"]
        await asyncio.sleep(2)


async def main():
    async with httpx.AsyncClient(timeout=60.0) as client:
        # --- Fase 1: disparar las 5 a la vez y medir cuanto tarda ---
        print("Disparando 5 peticiones concurrentes...")
        t0 = time.time()
        job_ids = await asyncio.gather(
            *[crear_job(client, c) for c in CONSULTAS]
        )
        t1 = time.time()
        print("Las 5 aceptadas en " + str(round(t1 - t0, 3)) + " segundos.")
        print("(Si es < 1 seg, la API NO se bloqueo. Ese es el punto.)")
        for jid in job_ids:
            print("  - " + jid)

        # --- Fase 2: esperar a que todas terminen ---
        print(chr(10) + "Esperando que terminen (polling)...")
        resultados = await asyncio.gather(
            *[esperar_job(client, jid) for jid in job_ids]
        )
        print(chr(10) + "Resultados finales:")
        for jid, status in resultados:
            print("  - " + jid + " -> " + status)

    print(chr(10) + "PRUEBA DE CARGA TERMINADA")


asyncio.run(main())
