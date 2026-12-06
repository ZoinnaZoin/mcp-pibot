import subprocess
import base64
from pathlib import Path
from datetime import datetime
from robot import pigpio, ROBOT_HOST


class CameraController:
    """Contrôleur caméra via SSH (ou simulation)."""

    def __init__(
        self,
        pi: "pigpio.pi | None" = None,
        host: str | None = None,
        ssh_user: str = "pi",
        capture_dir: str = "/tmp/pibot_captures",
    ):
        self.pi = pi
        self.host = host or ROBOT_HOST
        self.ssh_user = ssh_user
        self.remote_dir = capture_dir
        self.local_dir = Path("./captures")
        self.local_dir.mkdir(parents=True, exist_ok=True)

        self.fallback_image = self.local_dir / "image.jpg"
        if not self.fallback_image.exists():
            print("⚠️  Aucune image fallback trouvée — place un fichier 'image.jpg' dans le dossier 'captures/'")

    def _ssh_run(self, command: str, timeout: int = 30) -> str:
        """Exécute une commande sur le Pi via SSH."""
        result = subprocess.run(
            ["ssh", f"{self.ssh_user}@{self.host}", command],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode != 0:
            raise RuntimeError(f"SSH error: {result.stderr.strip()}")
        return result.stdout.strip()

    def capture(self, filename: str | None = None) -> dict[str, str]:
        """Prend une photo sur le Pi. Si ça échoue, renvoie fallback 'image.jpg'."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"capture_{timestamp}.jpg"

        remote_path = f"{self.remote_dir}/{filename}"

        try:
            self._ssh_run(f"mkdir -p {self.remote_dir}")
            self._ssh_run(
                f"libcamera-still -o {remote_path} "
                f"--width 640 --height 480 -t 1000 --nopreview"
            )
            b64_data = self._ssh_run(f"base64 -w0 {remote_path}")

        except Exception as e:
            print(f"⚠️ Capture échouée : {e}, utilisation de l'image fallback")
            if not self.fallback_image.exists():
                raise RuntimeError(
                    "Pas de Pi connecté et pas d'image fallback. "
                    "Place un fichier 'image.jpg' dans le dossier 'captures/'."
                )
            with self.fallback_image.open("rb") as f:
                b64_data = base64.b64encode(f.read()).decode()
            remote_path = str(self.fallback_image)

        return {
            "path": remote_path,
            "base64_data": b64_data,
        }