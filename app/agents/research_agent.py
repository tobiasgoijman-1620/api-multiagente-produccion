from dotenv import load_dotenv
load_dotenv()
"""
Agente Investigador: especialista en BUSCAR datos en el catalogo de
Conexco. Tiene una sola herramienta acotada: buscar_producto.
"""
from langchain_anthropic import ChatAnthropic
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

# -- Base de datos simulada (catalogo Conexco) -----------------
CATALOGO = {
    "cables": [
        {"producto": "Cable subterraneo 2x6", "precio": 8500, "stock": 120},
        {"producto": "Cable unipolar 2.5mm", "precio": 1200, "stock": 500},
    ],
    "termicas": [
        {"producto": "Termica 2x25 SICA", "precio": 15400, "stock": 40},
        {"producto": "Disyuntor 2x40", "precio": 28900, "stock": 15},
    ],
    "iluminacion": [
        {"producto": "Lampara LED 50W high power", "precio": 9800, "stock": 60},
    ],
}


@tool
def buscar_producto(categoria: str) -> str:
    """Busca productos del catalogo de Conexco por categoria y devuelve
    su precio y stock. Categorias validas: 'cables', 'termicas',
    'iluminacion'. Usar para consultar que productos hay y a que precio."""
    categoria = categoria.lower().strip()
    productos = CATALOGO.get(categoria)
    if not productos:
        return (f"No existe la categoria '{categoria}'. "
                f"Validas: cables, termicas, iluminacion.")
    lineas = [
        f"- {p['producto']}: ${p['precio']} (stock: {p['stock']} u.)"
        for p in productos
    ]
    return f"Productos en '{categoria}':\n" + "\n".join(lineas)


# create_react_agent arma un agente ReAct completo (como el de la
# pre-entrega 5) en una sola linea: modelo + herramienta + ciclo.
_modelo = ChatAnthropic(model="claude-sonnet-4-6", temperature=0)

research_agent = create_react_agent(
    _modelo,
    tools=[buscar_producto],
    prompt=(
        "Sos un agente investigador. Tu unica tarea es buscar informacion "
        "de productos en el catalogo de Conexco usando la herramienta "
        "buscar_producto. Devolve los datos crudos que encuentres, sin "
        "hacer calculos ni analisis (de eso se encarga otro agente)."
    ),
)
