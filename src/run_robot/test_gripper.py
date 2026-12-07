import time
from pymycobot import MyCobot280

PORT = "/dev/ttyACM0"
BAUD = 115200


def connect():
    mc = MyCobot280(PORT, BAUD)
    mc.power_on()
    time.sleep(1.0)
    try:
        mc.set_HTS_gripper_torque(900)
    except Exception:
        pass
    return mc


def status(mc, label=""):
    val = mc.get_gripper_value()
    moving = mc.is_gripper_moving()
    prefix = f"[{label}] " if label else ""
    print(f"{prefix}gripper_value={val}, is_gripper_moving={moving}")


def step_power_cycle(mc):
    print("\n--- 1. Power Cycle Gripper / Arm ---")
    mc.power_off()
    time.sleep(1.5)
    mc.power_on()
    time.sleep(1.5)
    try:
        mc.set_HTS_gripper_torque(900)
    except Exception:
        pass
    status(mc, "after power cycle")


def step_release_and_repower(mc):
    print("\n--- 2. Release Servos to Free Mechanical Bind ---")
    print("Support the arm/gripper with your hand first.")
    input("Press Enter to release all servos...")
    mc.release_all_servos()
    input("Gently free/position the jaws by hand, then press Enter to re-enable power...")
    mc.power_on()
    time.sleep(1.0)
    try:
        mc.set_HTS_gripper_torque(900)
    except Exception:
        pass
    status(mc, "after re-power")


def step_recalibrate(mc):
    print("\n--- 3. Recalibrate Gripper Endpoint ---")
    print("Hold the jaws at your target reference (fully closed if 0 = shut).")
    input("Hold jaws steady and press Enter to run set_gripper_calibration()...")
    mc.set_gripper_calibration()
    time.sleep(1.5)
    status(mc, "after calibration")


def step_test_commands(mc):
    print("\n--- 4. Test Open / Close Commands ---")
    print("Trying set_gripper_value(100, 40)...")
    mc.set_gripper_value(100, 40)
    time.sleep(2.0)
    status(mc, "after value(100)")

    print("Trying set_gripper_state(0, 40)...")
    mc.set_gripper_state(0, 40)
    time.sleep(2.0)
    status(mc, "after state(0)")

    print("Trying combined wake-up: state(0) -> value(100)...")
    mc.set_gripper_state(0, 40)
    time.sleep(0.5)
    mc.set_gripper_value(100, 40)
    time.sleep(2.0)
    status(mc, "after combined open")

    ans = input("Test closing (value(0) / state(1))? [y/N]: ").strip().lower()
    if ans == "y":
        mc.set_gripper_value(0, 30)
        time.sleep(1.5)
        status(mc, "after value(0)")
        mc.set_gripper_state(1, 30)
        time.sleep(1.5)
        status(mc, "after state(1)")


def main():
    mc = connect()
    status(mc, "initial")

    fixes = [
        ("Power cycle", step_power_cycle),
        ("Release servos & unbind", step_release_and_repower),
        ("Recalibrate gripper", step_recalibrate),
        ("Test open/close commands", step_test_commands),
    ]

    for name, fn in fixes:
        choice = input(f"\nRun '{name}'? [Y/n/q]: ").strip().lower()
        if choice == "q":
            break
        if choice != "n":
            fn(mc)

    status(mc, "final")


if __name__ == "__main__":
    main()