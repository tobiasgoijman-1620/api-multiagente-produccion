"""
Prueba del grafo AISLADO (sin FastAPI todavia).
Verifica los dos caminos del HITL:
  1. Presupuesto chico  -> el grafo termina solo, sin frenar.
  2. Presupuesto grande -> el grafo se INTERRUMPE esperando aprobacion,
     y despues lo reanudamos simulando el OK humano.
El estado se persiste en Redis via el checkpointer.
"""
from dotenv import load_dotenv
load_dotenv()

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.redis import RedisSaver
from langgraph.types import Command

from app.graph import construir_grafo

REDIS_URL = "redis://localhost:6379"


def separador(titulo):
    print(chr(10) + "=" * 60)
    print(titulo)
    print("=" * 60)


with RedisSaver.from_conn_string(REDIS_URL) as checkpointer:
    # Inicializa los indices en Redis (solo hace falta la 1ra vez,
    # pero llamarlo de nuevo no rompe nada).
    checkpointer.setup()

    app = construir_grafo(checkpointer)

    # ---------- CASO 1: presupuesto CHICO (no debe frenar) ----------
    separador("CASO 1: presupuesto chico (no requiere aprobacion)")
    consulta_chica = HumanMessage(
        content=(
            "Necesito un presupuesto: 10 cables subterraneos 2x6 y "
            "5 termicas 2x25. Busca precios y calcula el total."
        )
    )
    config1 = {"configurable": {"thread_id": "caso-chico-1"}}
    estado_inicial = {
        "messages": [consulta_chica],
        "next_agent": "",
        "monto_total": 0.0,
        "aprobado": False,
    }
    resultado1 = app.invoke(estado_inicial, config1)
    print(chr(10) + "RESPUESTA FINAL:")
    print(resultado1["messages"][-1].content)
    print(chr(10) + "Monto detectado: " + str(resultado1.get("monto_total")))

    # ---------- CASO 2: presupuesto GRANDE (debe frenar) ----------
    separador("CASO 2: presupuesto grande (requiere aprobacion)")
    consulta_grande = HumanMessage(
        content=(
            "Necesito un presupuesto grande: 100 cables subterraneos 2x6, "
            "50 termicas 2x25 y 30 tableros. Busca precios y calcula el total."
        )
    )
    config2 = {"configurable": {"thread_id": "caso-grande-1"}}
    estado_inicial2 = {
        "messages": [consulta_grande],
        "next_agent": "",
        "monto_total": 0.0,
        "aprobado": False,
    }
    resultado2 = app.invoke(estado_inicial2, config2)

    # Si el grafo se interrumpio, en el resultado aparece la clave "__interrupt__"
    if "__interrupt__" in resultado2:
        print(chr(10) + ">> EL GRAFO SE PAUSO esperando aprobacion humana.")
        info = resultado2["__interrupt__"][0].value
        print(">> Motivo: " + info["motivo"])
        print(">> Monto: " + str(info["monto_total"]))

        print(chr(10) + ">> Simulamos que el humano APRUEBA...")
        resultado_final = app.invoke(Command(resume=True), config2)
        print(chr(10) + "RESPUESTA FINAL (despues de aprobar):")
        print(resultado_final["messages"][-1].content)
        print("Aprobado: " + str(resultado_final.get("aprobado")))
    else:
        print(chr(10) + "OJO: el grafo NO se pauso. Monto detectado: "
              + str(resultado2.get("monto_total")))
        print("(Si el monto no supero 500000, no frena. Revisar montos del catalogo.)")

print(chr(10) + "PRUEBA TERMINADA")
