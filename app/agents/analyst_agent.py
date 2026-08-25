from dotenv import load_dotenv
load_dotenv()
"""
Agente Analista: especialista en PROCESAR datos (calculos). Tiene una
herramienta acotada: calcular, que evalua una operacion aritmetica.
"""
from langchain_anthropic import ChatAnthropic
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent


@tool
def calcular(expresion: str) -> str:
    """Evalua una expresion aritmetica simple y devuelve el resultado.
    Ejemplos de expresion: '8500 * 10', '15400 + 28900', '(8500*3)+(15400*2)'.
    Usar para sumar precios, multiplicar cantidades por precios, o calcular
    totales de un presupuesto."""
    # Seguridad: solo permitimos numeros y operadores basicos, nada de codigo.
    permitidos = set("0123456789+-*/(). ")
    if not set(expresion).issubset(permitidos):
        return "Expresion invalida: solo se permiten numeros y + - * / ( )."
    try:
        resultado = eval(expresion, {"__builtins__": {}}, {})
        return f"Resultado de '{expresion}' = {resultado}"
    except Exception as e:
        return f"No pude calcular '{expresion}': {e}"


_modelo = ChatAnthropic(model="claude-sonnet-4-6", temperature=0)

analyst_agent = create_react_agent(
    _modelo,
    tools=[calcular],
    prompt=(
        "Sos un agente analista. Tu tarea es hacer calculos sobre los datos "
        "que ya obtuvo el investigador (sumar precios, calcular totales de un "
        "presupuesto, etc.) usando la herramienta calcular. No busques "
        "productos: usa los datos que ya estan en la conversacion."
    ),
)
