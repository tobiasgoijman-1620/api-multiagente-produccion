"""
Orquestador multi-agente (del Modulo 6) + adaptaciones de produccion:
- El analista guarda el monto total en el estado.
- Un nodo de aprobacion humana (HITL) que se interrumpe si el monto
  supera el umbral y todavia no fue aprobado.
- El grafo se compila con un checkpointer (Redis) que se inyecta desde
  afuera, para que el estado persista y el interrupt pueda reanudarse.
"""
import re
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from app.state import SupervisorState
from app.agents.research_agent import research_agent
from app.agents.analyst_agent import analyst_agent

# Umbral de aprobacion: presupuestos por encima de este monto (en $)
# requieren aprobacion humana antes de cerrar.
UMBRAL_APROBACION = 500000

supervisor_llm = ChatAnthropic(model="claude-sonnet-4-6", temperature=0)

PROMPT_SUPERVISOR = """Sos el SUPERVISOR de un equipo de dos agentes especialistas:

- "investigador": busca datos de productos en el catalogo de Conexco
  (precios, stock). Usalo cuando falten datos que haya que buscar.
- "analista": hace calculos sobre datos YA obtenidos (sumas, totales,
  comparaciones). Usalo cuando ya hay datos y falta procesarlos.

Tu trabajo es leer la conversacion y decidir el PROXIMO paso. Antes de
finalizar, VALIDA que la respuesta cumpla esta rubrica:
  1. Estan todos los datos que pidio el usuario (precios y/o stock)?
  2. Si el usuario pidio un calculo o total, ya se hizo?
  3. El resultado del analista es coherente con los datos del investigador?

Reglas de decision:
- Si falta buscar algun dato -> "investigador"
- Si hay datos pero falta el calculo, o el calculo esta incompleto o
  incoherente -> "analista"
- Si la rubrica se cumple entera y la pregunta esta respondida -> "FIN"

Responde con UNA SOLA palabra, exactamente una de estas:
"investigador", "analista" o "FIN". No expliques nada."""


def historial_a_texto(mensajes) -> str:
    lineas = []
    for m in mensajes:
        rol = m.__class__.__name__.replace("Message", "")
        contenido = m.content if isinstance(m.content, str) else str(m.content)
        lineas.append("[" + rol + "] " + contenido)
    return chr(10).join(lineas)


def supervisor_node(state: SupervisorState) -> dict:
    conversacion = historial_a_texto(state["messages"])
    pregunta = HumanMessage(
        content=(
            "Esta es la conversacion hasta ahora:" + chr(10) + chr(10)
            + conversacion + chr(10) + chr(10)
            + "Segun las reglas, responde con UNA sola palabra "
            + "(investigador / analista / FIN): quien debe intervenir ahora?"
        )
    )
    mensajes = [SystemMessage(content=PROMPT_SUPERVISOR), pregunta]
    respuesta = supervisor_llm.invoke(mensajes)
    decision = respuesta.content.strip().lower()

    if "investigador" in decision:
        siguiente = "investigador"
    elif "analista" in decision:
        siguiente = "analista"
    else:
        siguiente = "FIN"

    print("[SUPERVISOR] decide -> " + siguiente)
    return {"next_agent": siguiente}


def investigador_node(state: SupervisorState) -> dict:
    print("[INVESTIGADOR] trabajando...")
    contexto = historial_a_texto(state["messages"])
    entrada = HumanMessage(
        content=(
            "Contexto de la conversacion:" + chr(10) + chr(10) + contexto
            + chr(10) + chr(10)
            + "Busca en el catalogo los datos que hagan falta para avanzar."
        )
    )
    resultado = research_agent.invoke({"messages": [entrada]})
    ultimo = resultado["messages"][-1]
    return {"messages": [AIMessage(content="[INVESTIGADOR] " + ultimo.content)]}


def analista_node(state: SupervisorState) -> dict:
    print("[ANALISTA] trabajando...")
    contexto = historial_a_texto(state["messages"])
    entrada = HumanMessage(
        content=(
            "Contexto de la conversacion:" + chr(10) + chr(10) + contexto
            + chr(10) + chr(10)
            + "Hace los calculos que hagan falta con los datos de arriba."
        )
    )
    resultado = analyst_agent.invoke({"messages": [entrada]})
    ultimo = resultado["messages"][-1]
    texto = ultimo.content

    # Extraer el monto total del texto del analista para el HITL.
    # Busca numeros con puntos de miles (ej 162.000) y toma el mas grande.
    numeros = re.findall(r"\d[\d.]*\d|\d", texto)
    monto = 0.0
    for n in numeros:
        valor = float(n.replace(".", ""))
        if valor > monto:
            monto = valor

    return {
        "messages": [AIMessage(content="[ANALISTA] " + texto)],
        "monto_total": monto,
    }


def aprobacion_humana_node(state: SupervisorState) -> dict:
    monto = state.get("monto_total", 0.0)
    aprobado = state.get("aprobado", False)

    # Si el monto es alto y todavia no se aprobo -> PAUSA el grafo.
    if monto > UMBRAL_APROBACION and not aprobado:
        print("[HITL] monto " + str(monto) + " supera el umbral. Esperando aprobacion...")
        decision = interrupt(
            {
                "motivo": "Presupuesto alto, requiere aprobacion humana",
                "monto_total": monto,
                "umbral": UMBRAL_APROBACION,
            }
        )
        # Cuando se reanuda, 'decision' trae lo que mando el humano.
        return {"aprobado": bool(decision)}

    # Monto chico o ya aprobado -> sigue sin frenar.
    print("[HITL] no requiere aprobacion (monto " + str(monto) + ").")
    return {}


def rutear(state: SupervisorState) -> Literal["investigador", "analista", "aprobacion"]:
    siguiente = state["next_agent"]
    if siguiente == "investigador":
        return "investigador"
    if siguiente == "analista":
        return "analista"
    # Cuando el supervisor dice FIN, pasa primero por el nodo de aprobacion.
    return "aprobacion"


def construir_grafo(checkpointer):
    workflow = StateGraph(SupervisorState)

    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("investigador", investigador_node)
    workflow.add_node("analista", analista_node)
    workflow.add_node("aprobacion", aprobacion_humana_node)

    workflow.add_edge(START, "supervisor")

    workflow.add_conditional_edges(
        "supervisor",
        rutear,
        {
            "investigador": "investigador",
            "analista": "analista",
            "aprobacion": "aprobacion",
        },
    )

    workflow.add_edge("investigador", "supervisor")
    workflow.add_edge("analista", "supervisor")
    workflow.add_edge("aprobacion", END)

    return workflow.compile(checkpointer=checkpointer)
