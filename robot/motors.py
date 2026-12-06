from robot import pigpio, ROBOT_HOST
import time


class MotorController:
    """Contrôleur des moteurs du robot via pigpiod.

    Selon l'environnement :
    - Sur le Pi : connexion locale à pigpiod
    - Sur le PC avec ROBOT_HOST : connexion distante au pigpiod du Pi
    - Sur le PC sans ROBOT_HOST : stub (simulation console)
    """

    def __init__(
        self,
        pi: pigpio.pi | None = None,
        left_fwd: int = 24,
        left_bwd: int = 23,
        right_fwd: int = 7,
        right_bwd: int = 8,
    ):
        # Connexion à pigpiod (locale, distante, ou stub)
        if pi is not None:
            self.pi = pi
        elif ROBOT_HOST:
            self.pi = pigpio.pi(ROBOT_HOST, 8888)
        else:
            self.pi = pigpio.pi()

        if not self.pi.connected:
            raise RuntimeError(
                "Impossible de se connecter à pigpiod"
                + (f" sur {ROBOT_HOST}:8888" if ROBOT_HOST else "")
            )

        self.left_fwd = left_fwd
        self.left_bwd = left_bwd
        self.right_fwd = right_fwd
        self.right_bwd = right_bwd

        # Initialiser les GPIO en sortie
        for gpio in [self.left_fwd, self.left_bwd,
                     self.right_fwd, self.right_bwd]:
            self.pi.set_mode(gpio, pigpio.OUTPUT)
            self.pi.write(gpio, 0)

    def forward(self, duration: float = 1.0) -> str:
        """Fait avancer le robot pendant `duration` secondes."""
        self.pi.write(self.left_fwd, 1)
        self.pi.write(self.left_bwd, 0)
        self.pi.write(self.right_fwd, 1)
        self.pi.write(self.right_bwd, 0)
        time.sleep(duration)
        self.emergency_stop()
        return f"Avancé pendant {duration} secondes."
        # TODO: Activer les GPIO de marche avant
        # TODO: Attendre `duration` secondes
        # TODO: Arrêter les moteurs
        # TODO: Retourner un message de confirmation



    def backward(self, duration: float = 1.0) -> str:
        """Fait reculer le robot pendant `duration` secondes."""
        self.pi.write(self.left_fwd, 0)
        self.pi.write(self.left_bwd, 1)
        self.pi.write(self.right_fwd, 0)
        self.pi.write(self.right_bwd, 1)
        time.sleep(duration)
        self.emergency_stop()
        return f"Reculé pendant {duration} secondes."

    def turn_left(self, duration: float = 0.5) -> str:
        """Fait tourner le robot à gauche."""
        # Indice : un moteur en avant, l'autre en arrière (ou arrêté)
        self.pi.write(self.left_fwd, 0)
        self.pi.write(self.left_bwd, 1)
        self.pi.write(self.right_fwd, 1)
        self.pi.write(self.right_bwd, 0)
        time.sleep(duration)
        self.emergency_stop()
        return f"Tourné à gauche pendant {duration} secondes."

    def turn_right(self, duration: float = 0.5) -> str:
        """Fait tourner le robot à droite."""
        self.pi.write(self.left_fwd, 1)
        self.pi.write(self.left_bwd, 0)
        self.pi.write(self.right_fwd, 0)
        self.pi.write(self.right_bwd, 1)
        time.sleep(duration)
        self.emergency_stop()
        return f"Tourné à droite pendant {duration} secondes."

    def emergency_stop(self) -> str:
        """Arrête tous les moteurs immédiatement."""
        for gpio in [self.left_fwd, self.left_bwd,
                     self.right_fwd, self.right_bwd]:
            self.pi.write(gpio, 0)
        return "Moteurs arrêtés"

    def cleanup(self):
        """Libère les ressources pigpio."""
        self.stop()
        self.pi.stop()
