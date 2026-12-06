# mcp-pibot

Serveur **MCP** (Model Context Protocol) en Python qui permet à un agent IA conversationnel, comme Claude Desktop, de **piloter à distance un robot pibot** (Raspberry Pi) : déplacements, servomoteur, prise de photo et état du système.

## Architecture

```
Claude Desktop ──(MCP, HTTP)──> server.py (PC) ──(pigpio, port 8888)──> pigpiod (Raspberry Pi) ──> moteurs, servo
                                         └────────────(SSH)────────────> caméra, état système
```

Le serveur détecte automatiquement son mode de fonctionnement :

| Mode | Condition | Comportement |
|---|---|---|
| Sur le Pi | pigpio installé, `ROBOT_HOST` non défini | pilote les GPIO en local |
| PC → Pi | `ROBOT_HOST=<IP du Pi>` | se connecte au démon pigpiod du Pi, et en SSH pour la caméra |
| Simulation | ni pigpio ni `ROBOT_HOST` | un stub affiche les appels GPIO dans la console |

## Ce que l'agent peut faire

**Outils MCP**

| Outil | Action |
|---|---|
| `move_forward`, `move_backward` | avancer ou reculer pendant une durée donnée (0,1 à 10 s) |
| `turn_left`, `turn_right` | tourner sur place |
| `emergency_stop` | couper immédiatement tous les moteurs |
| `set_servo_angle`, `detach_servo` | orienter le servomoteur (0 à 180°) puis le désarmer |
| `take_photo` | prendre une photo avec la caméra du Pi et la renvoyer à l'agent |
| `identify`, `ping` | identifier le robot et tester la connexion |

**Ressources** : `robot://status` (température CPU, mémoire, uptime) et `robot://captures/{filename}`.

**Prompt** : `patrol_mission`, qui génère une mission de patrouille (zone et nombre de photos).

## Structure

| Fichier | Rôle |
|---|---|
| `server.py` | serveur FastMCP : outils, ressources, prompt |
| `robot/motors.py` | contrôle des deux moteurs |
| `robot/servos.py` | contrôle du servomoteur |
| `robot/camera.py` | prise de photo sur le Pi via SSH |
| `robot/stub.py` | simulation de pigpio sans matériel |

## Lancer le projet

Prérequis : Python 3.10 ou plus récent et Poetry. Pour piloter le vrai robot : le démon `pigpiod` lancé sur le Pi et un accès SSH par clé à l'utilisateur `pi`.

```bash
poetry install

# Mode simulation (sans robot)
poetry run python server.py

# Mode réel, depuis le PC
export ROBOT_HOST=<IP du Pi>      # PowerShell : $env:ROBOT_HOST="<IP du Pi>"
poetry run python server.py
```

Le serveur écoute sur `http://localhost:8000/mcp` (transport streamable HTTP).

En mode simulation, `take_photo` renvoie une image de secours : placez un fichier `image.jpg` de votre choix dans le dossier `captures/`.

Configuration de Claude Desktop (`claude_desktop_config.json`) :

```json
{
  "mcpServers": {
    "pibot": {
      "command": "npx",
      "args": ["mcp-remote", "http://localhost:8000/mcp"]
    }
  }
}
```

## Stack

Python, SDK MCP (FastMCP), pigpio, SSH, Poetry, Raspberry Pi.
