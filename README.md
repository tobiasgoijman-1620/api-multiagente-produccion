# Pre-entrega 7 — API de producción y monitoreo activo

API REST (FastAPI) que expone el orquestador multi-agente del Módulo 6
como un servicio de producción: endpoints asíncronos, persistencia de
estado en Redis, observabilidad con LangSmith y un flujo Human-in-the-Loop
para aprobar tareas críticas.

El caso de uso es un asistente de presupuestos para **Conexco**
(materiales eléctricos): busca precios y stock en el catálogo y calcula
totales. Los presupuestos que superan un umbral requieren aprobación
humana antes de cerrarse.

## Arquitectura

Cliente
│ POST /tasks (consulta)
▼
FastAPI (app/main.py) ──► responde job_id al instante (no bloquea)
│ background task
▼
Worker (app/worker.py) ──► corre el grafo, persiste estado en Redis
│
▼
Grafo multi-agente (app/graph.py)
Supervisor ──► Investigador ──► Analista ──► Aprobación (HITL)
│
├──► Checkpointer de Redis (estado del grafo, permite pausar/reanudar)
└──► LangSmith (trazas de cada nodo)


### Componentes

- **`app/main.py`** — la API FastAPI. Endpoints asíncronos que encolan el
  trabajo y devuelven un `job_id` sin bloquear el event loop.
- **`app/worker.py`** — corre el grafo en segundo plano y persiste el
  estado del job en Redis (`PENDING` / `RUNNING` / `DONE` / `FAILED`).
  Captura excepciones y marca `FAILED` para que el cliente nunca quede
  esperando indefinidamente.
- **`app/graph.py`** — el orquestador multi-agente del M6, adaptado con un
  checkpointer de Redis y un nodo de aprobación humana (HITL).
- **`app/observability.py`** — activa el trazado de LangSmith.
- **`app/state.py`** — el estado compartido del grafo.
- **`app/agents/`** — los agentes especialistas (investigador + analista).

## Endpoints

| Método | Ruta | Qué hace |
|---|---|---|
| `GET`  | `/` | Health check |
| `POST` | `/tasks` | Crea un job, lo corre en background, devuelve `job_id` |
| `GET`  | `/tasks/{id}` | Consulta el estado del job (polling) |
| `POST` | `/tasks/{id}/approve` | Aprueba un job pausado por el HITL |

## Persistencia con Redis

Redis cumple dos roles:

1. **Estado de los jobs** — cada job se guarda como un JSON en la clave
   `job:{id}`, con su `status`, `result`, `error` y `needs_approval`. Es
   lo que consulta el endpoint de polling.
2. **Checkpointer del grafo** — `RedisSaver` (de `langgraph-checkpoint-redis`)
   guarda los checkpoints de LangGraph. Esto es lo que permite que el HITL
   pause la ejecución y la reanude después desde el mismo punto.

Redis se levanta con **Redis Stack** (incluye el módulo RediSearch que el
checkpointer necesita), vía Docker.

## Human-in-the-Loop (HITL)

Cuando un presupuesto supera el umbral (`UMBRAL_APROBACION`, por defecto
$500.000), el nodo de aprobación interrumpe el grafo con `interrupt()`. El
estado queda persistido en Redis y el job pasa a `PENDING` con
`needs_approval: true`. Al recibir un `POST /tasks/{id}/approve`, el grafo
se reanuda con `Command(resume=True)` y termina normalmente.

## Observabilidad

Con las variables `LANGSMITH_TRACING=true` y `LANGSMITH_API_KEY`
configuradas, LangSmith recibe automáticamente las trazas de cada nodo del
grafo y cada llamada al modelo. Ver capturas del dashboard en
`screenshots/`.

## Cómo levantar el proyecto

### 1. Redis Stack (con Docker)

```bash
docker run -d --name redis-stack -p 6379:6379 --restart unless-stopped redis/redis-stack-server:latest
```

Verificar que responde:

```bash
docker exec -it redis-stack redis-cli FT._LIST
```

### 2. Entorno de Python

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Variables de entorno

Copiar `.env.example` a `.env` y completar las claves:

ANTHROPIC_API_KEY=...
LANGSMITH_API_KEY=...
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=preentrega7-conexco
REDIS_URL=redis://localhost:6379


### 4. Levantar la API

```bash
uvicorn app.main:app --reload
```

La API queda en `http://127.0.0.1:8000`.

## Cómo probar

### Crear un presupuesto (normal)

```bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"consulta": "Necesito 10 cables subterraneos 2x6 y 5 termicas 2x25. Busca precios y calcula el total."}'
```

Devuelve un `job_id`. Consultar el estado:

```bash
curl http://127.0.0.1:8000/tasks/{job_id}
```

### Flujo HITL (presupuesto grande)

Un pedido grande (ej. 100 cables + 50 térmicas + 30 tableros) queda en
`PENDING` con `needs_approval: true`. Aprobarlo:

```bash
curl -X POST http://127.0.0.1:8000/tasks/{job_id}/approve
```

Al volver a consultarlo, termina en `DONE`.

### Prueba de carga (5 concurrentes)

```bash
python probar_carga.py
```

Dispara 5 peticiones simultáneas. La API las acepta en milisegundos
(no bloquea el event loop) y las procesa en segundo plano.

## Stack

- **FastAPI** + **Uvicorn** — API asíncrona
- **LangGraph** — orquestación multi-agente
- **Claude** (`claude-sonnet-4-6`) — el modelo de los agentes
- **Redis Stack** — estado de jobs + checkpointer del grafo
- **LangSmith** — observabilidad
