import os
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
import base64

from mcp.server.fastmcp import Context, FastMCP, Image
from mcp.server.session import ServerSession

from robot.motors import MotorController
from robot.servos import ServoController
from robot.camera import CameraController
from robot import pigpio, ROBOT_HOST


@dataclass
class RobotContext:
    motors: MotorController
    servo: ServoController
    my_camera: CameraController


@asynccontextmanager
async def robot_lifespan(server: FastMCP) -> AsyncIterator[RobotContext]:

    if ROBOT_HOST:
        pi = pigpio.pi(ROBOT_HOST, 8888)
    else:
        pi = pigpio.pi()

    if not pi.connected:
        raise RuntimeError("Impossible de se connecter à pigpiod")

    motors = MotorController(pi)
    servo = ServoController(pi)
    camera = CameraController(pi)

    host = os.environ.get("ROBOT_HOST", "local")
    print(f"🤖 Robot connecté (pigpio → {host})")

    try:
        yield RobotContext(
            motors=motors,
            servo=servo,
            my_camera=camera,
        )
    finally:
        motors.cleanup()
        servo.cleanup()
        print("🤖 Robot déconnecté proprement")


mcp = FastMCP("pibot", lifespan=robot_lifespan)


# ── Resources ─────────────────────────────────────────────────────────────────

def _ssh_command(command: str) -> str:
    """Exécute une commande sur le Pi via SSH."""
    result = subprocess.run(
        ["ssh", f"pi@{ROBOT_HOST}", command],
        capture_output=True, text=True, timeout=10,
    )
    return result.stdout.strip() if result.returncode == 0 else "N/A"


@mcp.resource("robot://status")
def get_robot_status() -> str:
    """État courant du robot : température CPU, mémoire, uptime."""
    if ROBOT_HOST:
        temp = _ssh_command("vcgencmd measure_temp")
        mem = _ssh_command("free -h")
        uptime = _ssh_command("uptime -p")
    else:
        temp = mem = uptime = "(mode simulation — pas de Pi connecté)"

    return f"Température: {temp}\nUptime: {uptime}\n\nMémoire:\n{mem}"


@mcp.resource("robot://captures/{filename}")
def get_capture(filename: str) -> str:
    """Récupère les métadonnées d'une capture photo."""
    from pathlib import Path
    # Cherche d'abord en local (Windows), sinon chemin Pi
    local_path = Path("./captures") / filename
    remote_path = Path(f"/tmp/pibot_captures/{filename}")

    filepath = local_path if local_path.exists() else remote_path

    if not filepath.exists():
        return f"Fichier {filename} non trouvé."
    stat = filepath.stat()
    return (
        f"Fichier: {filename}\n"
        f"Taille: {stat.st_size} octets\n"
        f"Modifié: {stat.st_mtime}"
    )


# ── Prompts ───────────────────────────────────────────────────────────────────

@mcp.prompt()
def patrol_mission(
    area: str = "bureau",
    photo_count: int = 3,
) -> str:
    """Génère une mission de patrouille pour le robot.

    Args:
        area: Zone de patrouille (ex: bureau, couloir, salle).
        photo_count: Nombre de photos à prendre pendant la patrouille.
    """
    return (
        f"Tu contrôles un robot pibot via les tools MCP disponibles. "
        f"Ta mission : effectuer une patrouille dans la zone '{area}'. "
        f"Avance, tourne, explore la zone en prenant {photo_count} photos "
        f"à différents points. Entre chaque déplacement, fais une pause "
        f"d'une seconde. Décris ce que tu fais à chaque étape. "
        f"Termine en faisant un résumé de la patrouille."
    )


# ── Caméra ────────────────────────────────────────────────────────────────────

@mcp.tool()
async def take_photo(ctx: Context[ServerSession, RobotContext]) -> Image:
    """Prend une photo avec la caméra du robot.

    Utilise l'image fallback si le Pi n'est pas connecté.

    Returns:
        L'image capturée par la caméra du robot.
    """
    await ctx.info("Déclenchement de la capture photo")
    my_camera = ctx.request_context.lifespan_context.my_camera
    result = my_camera.capture()
    await ctx.info(f"Photo capturée : {result['path']}")
    image_bytes = base64.b64decode(result["base64_data"])
    return Image(data=image_bytes, format="jpeg")


# ── Servo ─────────────────────────────────────────────────────────────────────

@mcp.tool()
async def set_servo_angle(
    ctx: Context[ServerSession, RobotContext],
    angle: int,
) -> str:
    """Positionne le servomoteur entre 0° et 180°.

    Args:
        angle: Angle cible en degrés (0 à 180).
    """
    if not 0 <= angle <= 180:
        return "Erreur : l'angle doit être entre 0 et 180 degrés."
    await ctx.info(f"Positionnement servo à {angle}°")
    servo = ctx.request_context.lifespan_context.servo
    result = servo.set_angle(angle)
    await ctx.info(f"Résultat: {result}")
    return result


@mcp.tool()
async def detach_servo(
    ctx: Context[ServerSession, RobotContext],
) -> str:
    """Désarme le servomoteur pour éviter la surchauffe."""
    await ctx.info("Désarmement du servo")
    servo = ctx.request_context.lifespan_context.servo
    result = servo.detach()
    await ctx.info(f"Résultat: {result}")
    return result


# ── Moteurs ───────────────────────────────────────────────────────────────────

@mcp.tool()
async def move_forward(
    ctx: Context[ServerSession, RobotContext],
    duration: float = 1.0,
) -> str:
    """Fait avancer le robot en ligne droite.

    Args:
        duration: Durée du déplacement en secondes (0.1 à 10.0).
    """
    if not 0.1 <= duration <= 10.0:
        return "Erreur : durée hors limites (0.1 - 10.0s)."
    await ctx.info(f"Avance pendant {duration}s")
    motors = ctx.request_context.lifespan_context.motors
    result = motors.forward(duration)
    await ctx.info(f"Résultat: {result}")
    return result


@mcp.tool()
async def move_backward(
    ctx: Context[ServerSession, RobotContext],
    duration: float = 1.0,
) -> str:
    """Fait reculer le robot en ligne droite.

    Args:
        duration: Durée du déplacement en secondes (0.1 à 10.0).
    """
    if not 0.1 <= duration <= 10.0:
        return "Erreur : durée hors limites (0.1 - 10.0s)."
    await ctx.info(f"Recule pendant {duration}s")
    motors = ctx.request_context.lifespan_context.motors
    result = motors.backward(duration)
    await ctx.info(f"Résultat: {result}")
    return result


@mcp.tool()
async def turn_left(
    ctx: Context[ServerSession, RobotContext],
    duration: float = 0.5,
) -> str:
    """Fait tourner le robot à gauche.

    Args:
        duration: Durée de la rotation en secondes (0.1 à 5.0).
    """
    if not 0.1 <= duration <= 5.0:
        return "Erreur : durée hors limites (0.1 - 5.0s)."
    await ctx.info(f"Tourne à gauche pendant {duration}s")
    motors = ctx.request_context.lifespan_context.motors
    result = motors.turn_left(duration)
    await ctx.info(f"Résultat: {result}")
    return result


@mcp.tool()
async def turn_right(
    ctx: Context[ServerSession, RobotContext],
    duration: float = 0.5,
) -> str:
    """Fait tourner le robot à droite.

    Args:
        duration: Durée de la rotation en secondes (0.1 à 5.0).
    """
    if not 0.1 <= duration <= 5.0:
        return "Erreur : durée hors limites (0.1 - 5.0s)."
    await ctx.info(f"Tourne à droite pendant {duration}s")
    motors = ctx.request_context.lifespan_context.motors
    result = motors.turn_right(duration)
    await ctx.info(f"Résultat: {result}")
    return result


@mcp.tool()
async def emergency_stop(
    ctx: Context[ServerSession, RobotContext],
) -> str:
    """Arrête immédiatement tous les moteurs du robot.

    À utiliser en cas de danger ou comportement inattendu.
    """
    await ctx.warning("🚨 Arrêt d'urgence déclenché !")
    motors = ctx.request_context.lifespan_context.motors
    motors.stop()
    await ctx.info("Moteurs stoppés")
    return "🚨 Arrêt d'urgence activé — moteurs stoppés"


# ── Utilitaires ───────────────────────────────────────────────────────────────

@mcp.tool()
async def identify(
    ctx: Context[ServerSession, RobotContext],
    verbose: bool = False,
) -> str:
    """Retourne les informations d'identification du robot.

    Args:
        verbose: Si True, inclut les détails système (OS, IP, uptime).
    """
    await ctx.info(f"Identification du robot (verbose={verbose})")
    import socket
    info = f"pibot — {socket.gethostname()}"
    if verbose:
        import platform
        uptime = subprocess.check_output(["uptime", "-p"]).decode().strip()
        ip = subprocess.check_output(
            ["hostname", "-I"]
        ).decode().strip().split()[0]
        info += f"\n  OS: {platform.platform()}"
        info += f"\n  IP: {ip}"
        info += f"\n  Uptime: {uptime}"
    await ctx.info(f"Résultat: {info}")
    return info


@mcp.tool()
async def ping(ctx: Context[ServerSession, RobotContext]) -> str:
    """Vérifie que le serveur MCP du robot est en ligne."""
    await ctx.info("Ping reçu")
    return "pong — pibot opérationnel !"


if __name__ == "__main__":
    mcp.run(transport="streamable-http")