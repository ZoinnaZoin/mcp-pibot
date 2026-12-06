from robot import pigpio, ROBOT_HOST


class ServoController:
    """Contrôleur de servomoteur via pigpiod.

    Les consignes PWM vont de 500 (min) à 2500 (max).
    0 désarme le servomoteur.
    """

    def __init__(
        self,
        pi: pigpio.pi | None = None,
        gpio: int = 16,
        min_pulse: int = 500,
        max_pulse: int = 2500,
    ):
        # Réutiliser une connexion pigpio existante ou en créer une
        if pi is not None:
            self.pi = pi
        elif ROBOT_HOST:
            self.pi = pigpio.pi(ROBOT_HOST, 8888)
        else:
            self.pi = pigpio.pi()

        if not self.pi.connected:
            raise RuntimeError("Impossible de se connecter à pigpiod")

        self.gpio = gpio
        self.min_pulse = min_pulse
        self.max_pulse = max_pulse

        self.pi.set_mode(self.gpio, pigpio.OUTPUT)

    def set_angle(self, angle: int) -> str:
        """Positionne le servomoteur à un angle donné (0-180°).

        Args:
            angle: Angle en degrés, entre 0 et 180.

        Returns:
            Message de confirmation.
        """

        if not 0 <= angle <= 180:
            return "Erreur : l'angle doit être entre 0 et 180 degrés."

        # Conversion angle -> largeur d'impulsion
        pulse = int(
            self.min_pulse + (angle / 180) * (self.max_pulse - self.min_pulse)
        )

        # Appliquer la consigne PWM
        self.pi.set_servo_pulsewidth(self.gpio, pulse)

        return f"Servomoteur positionné à {angle}° (pulse={pulse}µs)"



    def detach(self) -> str:
        """Désarme le servomoteur (arrête le signal PWM)."""
        self.pi.set_servo_pulsewidth(self.gpio, 0)
        return "Servomoteur désarmé"

    def cleanup(self):
        """Libère les ressources."""
        self.detach()