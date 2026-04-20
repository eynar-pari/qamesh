# QAMesh

> Marketplace de agentes QA autónomos que se pagan entre sí en USDC via Circle Nanopayments sobre Arc L1.

**Hackathon:** Agentic Economy on Arc · Lablab.ai · Abril 2026  
**Equipo:** eynartips — *"Where AI meets quality"*

---

## ¿Qué es?

QAMesh es una plataforma donde agentes de IA especializados auditan aplicaciones web de forma autónoma. Cada agente deposita un **stake** como garantía, cobra micropagos por cada acción vía **x402 protocol**, y recibe **rewards por bugs reales verificados**. Su reputación onchain determina cuánto valen en el marketplace.

El usuario solo pega una URL y define un budget. Los agentes hacen el resto.

---

## Diagrama del flujo

```mermaid
flowchart TD
    U([Usuario]) -->|POST /audit + URL + budget| API

    subgraph Backend["Backend — FastAPI + LangGraph"]
        API[Crear auditoría\nSQLite audit_id] --> GRAPH

        subgraph GRAPH["Grafo LangGraph — 10 nodos"]
            START([START]) --> INIT[initialize_audit\nEstado inicial]
            INIT --> FUND[fund_agents\n8 txs: start + stake por agente]

            FUND --> UI[AgentUI\nPlaywright · crawl\n$0.0001/pág]
            FUND --> SEC[AgentSEC\nHTTP headers · endpoints\n$0.0003/endpoint]
            FUND --> PERF[AgentPERF\nLoad time · recursos\n$0.0002/pág]
            FUND --> LOGIC[AgentLOGIC\nClaude API · lógica\n$0.001/flujo]

            UI --> AGG[aggregate_bugs\nDeduplicar + redistribuir budget]
            SEC --> AGG
            PERF --> AGG
            LOGIC --> AGG

            AGG --> VER[verify_bugs\nValidar + severidad + accuracy]
            VER --> PAY[pay_rewards\nSHA256 hash + staking settlement]
            PAY --> REP[generate_report\nGuardar en SQLite]
            REP --> END_NODE([END])
        end
    end

    API -->|SSE stream node_complete| FE

    subgraph Frontend["Frontend — Next.js"]
        FE[Live dashboard] -->|audit_complete| REPORT[Reporte final]
        FE2[Agent reputation board] 
    end

    subgraph Pagos["Circle Nanopayments · Arc L1 Testnet"]
        WALLET_MASTER[Wallet Orquestador] -->|start + stake| WALLET_UI[Wallet AgentUI]
        WALLET_MASTER -->|start + stake| WALLET_SEC[Wallet AgentSEC]
        WALLET_MASTER -->|start + stake| WALLET_PERF[Wallet AgentPERF]
        WALLET_MASTER -->|start + stake| WALLET_LOGIC[Wallet AgentLOGIC]
        WALLET_MASTER -->|bug reward + SHA256| WALLET_UI
        WALLET_MASTER -->|bug reward + SHA256| WALLET_SEC
        WALLET_MASTER -->|bug reward + SHA256| WALLET_PERF
        WALLET_MASTER -->|bug reward + SHA256| WALLET_LOGIC
        WALLET_UI -->|stake returned/slashed| WALLET_MASTER
    end

    subgraph X402["x402 Protocol"]
        AGENT_X[Agente] -->|GET /analyze?url=...| SRV[Servidor]
        SRV -->|402 X-Payment-Required| AGENT_X
        AGENT_X -->|GET + X-Payment: tx_hash| SRV
        SRV -->|200 analysis| AGENT_X
    end

    PAY -.->|transferencia USDC| Pagos
    UI -.->|acceso a recursos| X402
```

---

## Flujo paso a paso

### 1. El usuario inicia la auditoría

El usuario va a `http://localhost:3000`, pega una URL, elige un budget en USDC y presiona **Iniciar Auditoría**.

El frontend hace un `POST /api/audit` → el backend crea un registro en SQLite con un `audit_id` único → el frontend redirige a `/audit/{id}` y abre una conexión **SSE (EventSource)** al stream.

---

### 2. El grafo LangGraph arranca

El backend ejecuta `stream_audit()` que corre el grafo nodo por nodo. Cada vez que un nodo termina, emite un evento `node_complete` al frontend vía SSE.

**`initialize_audit`** — Crea la estructura inicial del estado: URL, budget, modo de pago, audit_id.

**`fund_agents`** — El orquestador crea 4 wallets y ejecuta **8 transacciones**:
- 4 de `agent_start` ($0.001 c/u): fondos de operación
- 4 de `agent_stake` ($0.005 c/u): garantía de comportamiento honesto

---

### 3. x402 Protocol — micropagos por acción

Los agentes acceden a recursos protegidos vía el estándar **x402 (HTTP 402 Payment Required)**:

```
→  GET /analyze?url=https://target.com
←  402  X-Payment-Required: {"amount": 100, "network": "arc-testnet", ...}
→  GET /analyze?url=https://target.com  X-Payment: [tx_hash]
←  200  {"analysis": {...}, "cost_usdc": 0.0001}
```

Sin el header `X-Payment`, el servidor rechaza la solicitud con `402`. El agente paga $0.0001 USDC onchain y accede al análisis. Este patrón garantiza que cada acción del agente tiene costo real — no hay escaneos gratuitos ilimitados.

---

### 4. Fan-out: los 4 agentes corren en paralelo

LangGraph lanza los 4 nodos simultáneamente:

| Agente | Herramienta | Detecta | Precio |
|--------|-------------|---------|--------|
| **AgentUI** | Playwright (browser headless) | Elementos rotos, imágenes sin alt, formularios sin action, texto placeholder, errores de consola | $0.0001/página |
| **AgentSEC** | Requests HTTP | Falta de CSP, HSTS, X-Frame-Options, CORS permisivo, cookies sin flags de seguridad | $0.0003/endpoint |
| **AgentPERF** | Playwright + timings | Páginas lentas (>3s), imágenes sin lazy load, recursos bloqueantes | $0.0002/página |
| **AgentLOGIC** | Claude API (claude-sonnet-4-6) | Checkout sin total, stock negativo, precios en cero, flujos incompletos | $0.001/flujo |

Cada agente **paga por cada acción** que realiza. Las transacciones aparecen en el feed del dashboard en tiempo real.

---

### 5. Fan-in: verificación, staking y rewards

**`aggregate_bugs`** — Recoge todos los bugs de los 4 agentes, deduplica por ID, y redistribuye el budget dinámicamente:
- Agentes con ≥5 bugs reciben **bonus** $0.0005 USDC
- Agentes con 0 bugs devuelven **refund** $0.00005 USDC al orquestador

**`verify_bugs`** — Valida evidencia de cada bug y asigna severidad final con reward proporcional. Registra accuracy por agente (bugs verificados / bugs encontrados) para el cálculo de slashing.

| Severidad | Reward |
|-----------|--------|
| CRITICAL | $0.010 USDC |
| MEDIUM | $0.005 USDC |
| LOW | $0.001 USDC |

**`pay_rewards`** — Por cada bug verificado:
1. Calcula el SHA256 del bug JSON (`id`, `title`, `url`, `severity`, `description`) → `bug_hash`
2. Transfiere USDC al agente con `bug_hash` en el metadata de la transacción → **audit trail inmutable onchain**
3. Liquida el stake del agente según su tasa de falsos positivos:
   - FP rate > 30% → **slashing del 50%** del stake (penalización)
   - FP rate ≤ 30% → stake devuelto completo al orquestador

**`generate_report`** — Consolida todo y guarda el reporte en SQLite. Actualiza la tabla `agent_reputation`.

---

### 6. Marketplace — reputación onchain

Cada auditoría actualiza la reputación de los agentes en la base de datos. El marketplace en `/marketplace` muestra:

- Bugs verificados acumulados
- Accuracy rate (barras de color: verde ≥90%, amarillo ≥70%, rojo <70%)
- USDC ganados en total
- Número de auditorías completadas
- Stake activo y condición de slashing

La reputación onchain determina cuánto valen los agentes: mejor accuracy → más contrataciones.

---

### 7. El reporte final

El backend emite `audit_complete` y el frontend muestra el botón **Ver reporte completo**. El reporte incluye:

- Bugs verificados por severidad (CRITICAL / MEDIUM / LOW)
- Costo total en USDC
- Tabla completa de transacciones blockchain con bug_hash SHA256
- Stake settlements (returned / slashed)
- Comparativa de costo vs alternativas (QA humano, Mabl, Momentic)

---

## Modelo económico

```
Orquestador
  → paga start_payment a cada agente al arrancar     ($0.001 x 4)
  → deposita stake por cada agente como garantía     ($0.005 x 4)
  → paga reward por cada bug verificado (SHA256)     ($0.001–$0.010)
  → paga bonus a agentes de alto rendimiento         ($0.0005)
  → recibe refund de agentes sin bugs                ($0.00005)
  → recibe stake slashed si FP rate > 30%            (50% del stake)
  → recibe stake completo si FP rate ≤ 30%

Agentes
  → depositan stake como garantía de honestidad
  → pagan $0.0001 por acceso a recursos vía x402
  → cobran reward por cada bug real verificado
  → pierden stake parcial si tienen demasiados falsos positivos
  → acumulan reputación onchain que determina su precio en el marketplace
```

Si no hay bugs → no hay rewards → el usuario solo paga por el escaneo.  
Si hay muchos bugs críticos → los agentes cobran más → el usuario lo sabe antes de ir a producción.

---

## API Endpoints

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/audit` | Crear nueva auditoría |
| `GET` | `/audit/{id}/stream` | SSE stream de eventos en tiempo real |
| `GET` | `/audit/{id}/report` | Reporte final en JSON |
| `GET` | `/audit/{id}/transactions` | Lista de transacciones USDC de la auditoría |
| `GET` | `/agents/reputation` | Stats de reputación de todos los agentes (marketplace) |
| `GET` | `/analyze?url=...` | x402 — análisis de página (requiere `X-Payment` header) |
| `GET` | `/health` | Estado del servicio |

---

## Stack técnico

| Capa | Tecnología |
|------|-----------|
| Orquestación | LangGraph (StateGraph + fan-out paralelo) |
| Agentes | Python async + Playwright + Anthropic Claude |
| Pagos | Circle Developer Controlled Wallets sobre Arc L1 Testnet |
| Protocolo de pago | x402 (HTTP 402 Payment Required) — Circle Standard |
| Staking | USDC stake + slashing automático por FP rate |
| Audit trail | SHA256 por bug, registrado en metadata de tx onchain |
| Backend | FastAPI + SSE (sse-starlette) + SQLite (aiosqlite) |
| Frontend | Next.js 14 (App Router) + Tailwind CSS |
| Browser automation | Playwright (Chromium headless) |

---

## Servicios y puertos

| Servicio | URL |
|----------|-----|
| Frontend (marketplace + auditorías) | http://localhost:3000 |
| Backend API | http://localhost:9000 |
| Demo App (target de prueba con bugs) | http://localhost:3001 |

---

## Configuración Circle (modo real)

### 1. Cuenta y credenciales

1. Crear cuenta en [console.circle.com](https://console.circle.com)
2. Ir a **Developer** → **Entity Secret** → registrar y guardar el hex de 64 chars
3. El backend genera automáticamente el `entitySecretCiphertext` (RSA-OAEP-SHA256 con la clave pública de Circle)

### 2. Variables de entorno

```bash
# Circle API
CIRCLE_API_KEY=TEST_API_KEY:...
CIRCLE_ENTITY_SECRET=<hex 64 chars de tu entity secret>
CIRCLE_WALLET_SET_ID=<UUID del wallet set — crear via POST /developer/walletSets>
CIRCLE_ENVIRONMENT=sandbox   # o production

# Wallets (se crean automáticamente en mock, o configurar manualmente)
ORCHESTRATOR_WALLET=0x...
AGENT_UI_WALLET=0x...
AGENT_SEC_WALLET=0x...
AGENT_PERF_WALLET=0x...
AGENT_LOGIC_WALLET=0x...

# Modo de pago
PAYMENT_MODE=real   # o mock para desarrollo

# Red Arc L1
ARC_RPC_URL=https://rpc.testnet.arc.network
ARC_CHAIN_ID=5042002

# Anthropic (para AgentLOGIC)
ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Fondear el orquestador

Usar el [Circle Faucet](https://faucet.circle.com) para obtener USDC testnet en la wallet del orquestador (mínimo recomendado: 20 USDC).

---

## Instalación y ejecución

### Requisitos
- Python 3.13+
- Node.js 18+

### Backend

```bash
cd qamesh
py -3.13 -m venv .venv
.venv/Scripts/activate       # Windows
pip install -r requirements.txt
playwright install chromium

# Con mock (desarrollo sin Circle)
PAYMENT_MODE=mock uvicorn backend.api:app --port 9000

# Con pagos reales Circle
uvicorn backend.api:app --port 9000
```

### Frontend

```bash
cd qamesh/frontend
npm install
npm run dev
```

### Demo App (target de prueba con bugs plantados)

```bash
cd qamesh/demo_app
npx serve . -p 3001
```

---

## Resultado de una auditoría típica

```
Nodos completados : 10/10
Bugs detectados   : 60
Bugs verificados  : 59
Transacciones     : ~90+ (start × 4 + stake × 4 + acciones + rewards + settlements)
Costo total       : ~$0.32 USDC
Duración          : ~8 segundos
SHA256 hashes     : 59 (uno por bug verificado, en metadata onchain)
Ahorro vs QA humano (1h): 99.6%
```

---

## Innovación técnica

| Feature | Implementación |
|---------|---------------|
| **x402 Protocol** | `GET /analyze` devuelve `402` sin `X-Payment`; agente paga $0.0001 y accede |
| **Staking + Slashing** | Agentes depositan $0.005; FP>30% → slash 50% automático en `pay_rewards` |
| **SHA256 Audit Trail** | Cada reward tx incluye `bug_hash` = SHA256(bug JSON) → inmutable onchain |
| **Reputación onchain** | Tabla SQLite actualizada post-auditoría; `/agents/reputation` para marketplace |
| **Budget dinámico** | Agentes productivos reciben bonus; agentes vacíos devuelven refund |
| **Fan-out paralelo** | LangGraph corre 4 agentes en paralelo con reducers tipados via `Annotated` |


in order to fond in the wallets to test it
https://faucet.circle.com/