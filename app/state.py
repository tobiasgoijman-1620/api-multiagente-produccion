"""
Estado compartido del orquestador multi-agente.
Es la "pizarra comun" que viaja por el grafo: todos los nodos
(supervisor y especialistas) leen y escriben aca.
"""
from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class SupervisorState(TypedDict):
    # El historial de mensajes (se acumula con add_messages, como en la 5)
    messages: Annotated[list[BaseMessage], add_messages]
    # A quien le toca trabajar ahora: "investigador", "analista" o "FIN".
    # El supervisor escribe aca su decision de ruteo.
    next_agent: str
    # Monto total del presupuesto calculado (lo llena el analista).
    # Sirve para que el nodo HITL decida si hace falta aprobacion humana.
    monto_total: float
    # Marca si el presupuesto ya fue aprobado por un humano.
    # Empieza en False; el endpoint de aprobacion lo pone en True.
    aprobado: bool
