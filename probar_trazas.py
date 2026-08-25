"""
Prueba que LangSmith reciba las trazas.
Corre una consulta simple por el grafo y, si el tracing esta activo,
la ejecucion completa (supervisor + agentes + llamadas al modelo)
deberia aparecer en el dashboard de LangSmith.
"""
from app.observability import init_observability

# Primero activamos/confirmamos la observabilidad.
activo = init_observability()

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.redis import RedisSaver

from app.graph import construir_grafo

REDIS_URL = "redis://localhost:6379"

with RedisSaver.from_conn_string(REDIS_URL) as checkpointer:
    checkpointer.setup()
    app = construir_grafo(checkpointer)

    consulta = HumanMessage(
        content=(
            "Necesito un presupuesto: 10 cables subterraneos 2x6 y "
            "5 termicas 2x25. Busca precios y calcula el total."
        )
    )
    config = {"configurable": {"thread_id": "traza-test-1"}}
    estado = {
        "messages": [consulta],
        "next_agent": "",
        "monto_total": 0.0,
        "aprobado": False,
    }

    resultado = app.invoke(estado, config)
    print(chr(10) + "RESPUESTA:")
    print(resultado["messages"][-1].content)

print(chr(10) + "Listo. Revisa el dashboard de LangSmith para ver la traza.")
