import sys
import time
from pymycobot import MyCobot280

PORT = "/dev/ttyACM0"
BAUD = 115200

# Tune these 3 values on your table (flip sign of SWEEP_DEG or TILT_DEG if direction is reversed)
TILT_DEG = 25   # J5 wrist tilt off-vertical for the "dustpan" scoop angle
SWEEP_DEG = 8   # J1 horizontal sweep across the surface to bunch the sock
TOUCH_DEG = 3   # Small J3 drop (~5 mm) to lightly contact the surface before closing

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
    mc.send_angles([0, 0, 0, 0, 0, 0], 50)
    time.sleep(4)


def _sweep_pick(pre_pose, pick_pose, touch_j3_delta, sweep_j1_delta, tilt_j5_delta, close_val=0):
    mc = _get_arm()
    j1, j2, j3, j4, j5, j6 = pick_pose

    # 1. Open wide and move over the side
    mc.set_gripper_value(100, 50)
    time.sleep(1)
    mc.send_angles(pre_pose, 50)
    time.sleep(3)

    # 2. Touch down slightly short of the sock with tilted wrist
    touch_pose = [j1 - sweep_j1_delta, j2, j3 + touch_j3_delta, j4, j5 + tilt_j5_delta, j6]
    mc.send_angles(touch_pose, 40)
    time.sleep(3)

    # 3. Sweep slowly along the surface to get under and bunch the fabric
    sweep_end = [j1, j2, j3 + touch_j3_delta, j4, j5 + tilt_j5_delta, j6]
    mc.send_angles(sweep_end, 20)
    time.sleep(2)

    # 4. Pitch wrist back toward vertical while closing to pin the bunched fabric
    mc.set_gripper_value(close_val, 50)
    mc.send_angles([j1, j2, j3 + touch_j3_delta, j4, j5, j6], 25)
    time.sleep(3)

    # 5. Lift slightly before returning home so the sock clears the box edge
    mc.send_angles([j1, j2, j3 - (2 * touch_j3_delta), j4, j5, j6], 40)
    time.sleep(1.5)
    mc.send_angles([0, 0, 0, 0, 0, 0], 50)
    time.sleep(5)


def grabLeft():
    _sweep_pick(
        pre_pose=[14, 0, 0, 0, -40, 0],
        pick_pose=[14, -140, 35, 15, -40, 0],
        touch_j3_delta=-TOUCH_DEG,
        sweep_j1_delta=SWEEP_DEG,
        tilt_j5_delta=TILT_DEG,
        close_val=0,
    )


def grabRight():
    _sweep_pick(
        pre_pose=[14, 0, 0, 0, 135, 0],
        pick_pose=[14, 140, -25, -15, 135, 0],
        touch_j3_delta=TOUCH_DEG,
        sweep_j1_delta=SWEEP_DEG,
        tilt_j5_delta=-TILT_DEG,
        close_val=0,
    )


def placeInBox():
    mc = _get_arm()
    mc.send_angles([16, 110, -25, 0, 135, 0], 50)
    time.sleep(6)
    mc.set_gripper_value(100, 50)
    time.sleep(3)


if __name__ == "__main__":
    cmd = sys.argv[1].lower() if len(sys.argv) > 1 else input("Test [left/right/place/home]: ").strip().lower()
    actions = {"left": grabLeft, "right": grabRight, "place": placeInBox, "home": home}
    if cmd in actions:
        actions[cmd]()
    else:
        print("Options: left, right, place, home")