# test_motors.py
from robot.motors import MotorController

mc = MotorController()
print(mc.forward(duration=1.0))   # Affiche les commandes GPIO simulées
print(mc.turn_left(duration=0.5))
mc.cleanup()
