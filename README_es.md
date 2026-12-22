# Discord To-Do Board

Un bot de Discord que alojas tú y que mantiene un tablero de proyectos en un canal. Todos lo editan con botones y el estado es un archivo JSON: sin base de datos ni panel web.

*[Read in English](README.md)*

![El tablero en Discord, con estado, prioridad, categoría, líder y ayudantes en cada tarjeta](docs/board.png)

## Funciones

- Un tablero fijo por canal, que se reconstruye en vivo cuando la gente actúa.
- Botones para todos: **Add · Take · Leave · Status · Priority · Edit**.
  Solo admins: **Lead · Delete**.
- **Estados** (En progreso · 🆕 Libre · Hecho), **prioridades**
  (Alta · En espera · Baja) que ordenan la lista, **categorías**, un
  **líder** y varios **ayudantes** por proyecto, ubicación y link.
- **Emoji automático** por tarjeta (del nombre, un `:shortcode:` o un emoji pegado).
- Lo hecho se tacha y **se auto-borra a los N días** (configurable).
- Slash commands: `/add`, `/take`, `/mine`, `/boardpost`.
- Corre **un tablero** o **varios** (ej: Construcción + Decoración) con un bot.
- **Webhook HTTP opcional** para agregar tareas desde fuera de Discord (apagado
  por defecto).
- **Guardia de canal opcional** que borra el chat suelto en el canal del tablero.

## Arranque rápido (Docker)

```bash
git clone https://github.com/CodeW4VE/discord-todo-board.git
cd discord-todo-board
cp .env.example .env      # edita: token + id del canal
docker compose up -d
```

## Arranque rápido (sin Docker)

```bash
pip install -r requirements.txt
cp .env.example .env      # edítalo
python bot.py
```

## Los dos valores que necesitas

1. **Token del bot**: [Discord Developer Portal](https://discord.com/developers/applications)
   → tu app → *Bot* → *Reset Token*. Invita al bot con los scopes *bot* +
   *applications.commands* y permiso para mandar mensajes / embeds en el canal.
2. **ID del canal**: en Discord, *Ajustes → Avanzado → Modo desarrollador*, y
   clic derecho en el canal → *Copiar ID del canal*.

Pones ambos en `.env` (`DISCORD_TOKEN`, `BOARD_CHANNEL_ID`) y arrancas. El bot
postea el tablero solo.

## Configuración

Todo por variables de entorno (mira `.env.example`):

| Variable | Default | Qué |
|---|---|---|
| `DISCORD_TOKEN` | – (obligatorio) | Token del bot |
| `BOARD_CHANNEL_ID` | – | Canal del tablero único |
| `BOARD_TITLE` | `Projects` | Título del tablero |
| `BOARD_COLOR` | `0x3BA7FF` | Color de acento (hex) |
| `BOARD_BLURB` | … | Línea de intro bajo el título |
| `BOARDS_CONFIG` | – | Ruta a un JSON para **varios** tableros |
| `DONE_TTL_DAYS` | `5` | Auto-borrar lo hecho a los N días (`0` = nunca) |
| `DATA_DIR` | `./data` | Dónde vive el estado JSON |
| `GUARD_ENABLED` | `false` | Borra mensajes sueltos en los canales del tablero |
| `MEMBERS_INTENT` | `false` | Necesario para la búsqueda de **Lead** + @menciones |
| `WEBHOOK_SECRET` | – | Ponlo para prender el webhook HTTP |
| `WEBHOOK_HOST` / `WEBHOOK_PORT` | `0.0.0.0` / `8099` | Bind del webhook |

## Varios tableros

Pon `BOARDS_CONFIG=boards.json` y describe cada tablero (ver
`boards.example.json`). Cada clave entra en los IDs de los botones, así que
usa minúsculas `a-z0-9_`.

## Webhook (opcional, apagado por defecto)

Pon `WEBHOOK_SECRET` con un texto largo y aleatorio para prenderlo:

```bash
curl -X POST http://tu-host:8099/task \
  -H "Authorization: Bearer TU_SECRETO" \
  -H "Content-Type: application/json" \
  -d '{"name": "Arreglar el piston bolt", "priority": "high", "desc": "pared norte"}'
```

Apunta a un tablero puntual con `POST /task/<clave>`. Cualquiera con el secreto
puede agregar tareas, así que **exponlo solo detrás de HTTPS** y rótalo si se filtra.

## Notas de permisos / intents

- El bot necesita **Enviar mensajes** y **Insertar enlaces** en el canal.
- **Lead** y las @menciones clicables necesitan el intent privilegiado
  *Server Members*: pon `MEMBERS_INTENT=true` **y** actívalo en el Dev Portal.
- La **guardia de canal** (`GUARD_ENABLED=true`) necesita **Gestionar mensajes**
  en esos canales.

## Licencia

[MIT](LICENSE)
