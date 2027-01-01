# MeisPlayer Party & Link Relay (`party-server`)

Cloudflare Worker (`meisplayer-party.raiversawada.workers.dev`) que da soporte en tiempo real a dos funciones independientes de MeisPlayer (PC y Android) sin cuentas de usuario ni almacenamiento permanente de datos personales.

## Arquitectura (2 Durable Objects aislados en 1 Worker)

Mantener ambos servicios en un solo Worker con **2 clases Durable Object separadas** es la opción óptima en Cloudflare:
- La cuota gratuita (100.000 peticiones/día) es por cuenta, no por Worker, así que separar en 2 Workers no aumenta cuota.
- Cada clase tiene su propio **almacenamiento SQLite aislado**, su propio ciclo de vida y sus propias métricas en el panel de Cloudflare.
- Un solo `npx wrangler deploy` mantiene sincronizado todo el backend.

| Binding | Clase DO | Migración | Rutas | Propósito |
| --- | --- | --- | --- | --- |
| `ROOMS` | `Room` (`src/room.js`, `src/party.js`) | `v1` | `POST /rooms`, `WS /rooms/:code` | Party Online: cola compartida, reproducción sincronizada y semillas (`seeds`, máx. 3 `videoId` por miembro) para recomendaciones conjuntas. |
| `LINKS` | `LinkRelay` (`src/link.js`) | `v2` | `WS /link/pair-:sha256_32hex`, `WS /link/pc-:pcId` | Puente ciego cifrado E2E (WebSocket Hibernation, hasta 5 teléfonos simultáneos por PC, máx. 512 KB/frame) para emparejar y controlar dispositivos en redes distintas cuando falla LAN. |

- Si el teléfono entra antes que la PC, el puente guarda su saludo (`hello`, cifrado) y se lo entrega cuando ella entra; si no llega en 6 s, avisa `online: false` y el teléfono reintenta más tarde.

## Seguridad, privacidad y consumo
- **Cifrado real de extremo a extremo (ECDH P-256 + LinkCrypto):** el canal de emparejamiento usa un identificador opaco (`PBKDF2-SHA256(code, "meis-pair-channel", 100.000 vueltas)` truncado a 32 hex; el código nunca aparece en la URL) y negocia una clave efímera **ECDH P-256** entre PC y teléfono mezclada con el código. El Worker jamás puede derivar la clave permanente ni leer mensajes.
- **Payloads grandes de Wrapped:** límite de frame en **512 KB** para soportar resúmenes anuales de hasta 400 canciones sin cortes.
- **Múltiples teléfonos + desconexión inmediata:** `LinkRelay` enruta por `device` (hasta 5 teléfonos simultáneos por PC) y envía `{ t: "bye", device }` a la PC en cuanto un teléfono se desconecta, evitando heartbeats innecesarios y consumo de cuota.
- **WebSocket Hibernation:** `LinkRelay` y `Room` usan `ctx.acceptWebSocket(...)`. Mientras los dispositivos están conectados en reposo (o uno se suspende), el Durable Object hiberna y **no consume CPU ni peticiones extra**.
- **Limpieza automática (TTL):** los canales de emparejamiento `pair-*` caducan a los 5 minutos y los canales `pc-*` se limpian tras inactividad mediante `alarm()`.
- **Rate limits aislados (`wrangler.jsonc`):** `NEW_ROOMS` (5/min), `JOINS` (30/min para Party Online) y `LINK_CONNECTS` (20/min exclusivo para el puente, sin poder bloquear nunca una Party Online).

## Pruebas y despliegue
```bash
cd party-server
npm test
npx wrangler deploy
```

> **Nota para Cloudflare / migración `v2`:** al ejecutar `npx wrangler deploy`, Wrangler aplica automáticamente la migración `v2` (`new_sqlite_classes: ["LinkRelay"]`) declarada en `wrangler.jsonc`. No es necesario crear tablas D1 ni modificar el panel manualmente.
