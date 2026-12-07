import sys
import time
from pymycobot import MyCobot280

PORT = "/dev/ttyACM0"
BAUD = 115200

OPEN_VAL = 55
CLOSE_VAL = 0
HOVER_MM = 35.0  # Vertical clearance above the nudged contact Z

# Replace with the final Coords [x, y, z, rx, ry, rz] from teach_grip.py
GRAB_LEFT_COORDS = [150.0, -40.0, 120.0, 180.0, 0.0, 0.0]
GRAB_RIGHT_COORDS = [150.0, 40.0, 120.0, 180.0, 0.0, 0.0]
PLACE_BOX_ANGLES = [16, 110, -25, 0, 135, 0]

_mc = None


def _get_arm():
    global _mc
    if _mc is None:
        _mc = MyCobot280(PORT, BAUD)
        _mc.power_on()
        time.sleep(1)
        _mc.set_HTS_gripper_torque(900)
    return _mc


def home():
    mc = _get_arm()
    mc.send_angles([0, 0, 0, 0, 0, 0], 40)
    time.sleep(3.0)


def _pick_at_coords(target_coords):
    mc = _get_arm()
    hover_coords = target_coords[:]
    hover_coords[2] += HOVER_MM

    # Open partially and move vertically over the target (x, y)
    mc.set_gripper_value(OPEN_VAL, 40)
    time.sleep(1.0)
    mc.send_coords(hover_coords, 30, 1)
    time.sleep(2.5)

    # Descend straight down (mode=1) to the nudged contact Z before closing
    mc.send_coords(target_coords, 20, 1)
    time.sleep(2.0)

    # Close jaws, then lift straight up along Z before returning home
    mc.set_gripper_value(CLOSE_VAL, 25)
    time.sleep(1.5)
    mc.send_coords(hover_coords, 25, 1)
    time.sleep(2.0)

    home()


def grabLeft():
    _pick_at_coords(GRAB_LEFT_COORDS)


def grabRight():
    _pick_at_coords(GRAB_RIGHT_COORDS)


def placeInBox():
    mc = _get_arm()
    mc.send_angles(PLACE_BOX_ANGLES, 40)
    time.sleep(4.0)
    mc.set_gripper_value(OPEN_VAL, 40)
    time.sleep(1.5)
    mc.set_gripper_value(100, 40)
    time.sleep(1.5)
    home()


if __name__ == "__main__":
    cmd = sys.argv[1].lower() if len(sys.argv) > 1 else input("Test [left/right/place/home]: ").strip().lower()
    actions = {"left": grabLeft, "right": grabRight, "place": placeInBox, "home": home}
    if cmd in actions:
        actions[cmd]()
    else:
        print("Options: left, right, place, home")