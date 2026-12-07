#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cleanup() {
    echo ""
    echo "Shutting down LIMO drivers and Python sequence..."
    local pids
    pids="$(jobs -p)"
    if [ -n "$pids" ]; then
        kill $pids 2>/dev/null || true
        wait $pids 2>/dev/null || true
    fi
    echo "Clean shutdown complete."
}
trap cleanup EXIT INT TERM

source /opt/ros/noetic/setup.bash
source /home/agilex/agilex_ws/devel/setup.bash 2>/dev/null || true

unset ROS_IPV6
export ROS_IP=127.0.0.1
export ROS_MASTER_URI=http://127.0.0.1:11311

echo "[1/4] Launching LIMO base drivers..."
roslaunch limo_bringup limo_start.launch > /tmp/limo_base.log 2>&1 &

echo "[2/4] Waiting for base driver (/cmd_vel, /odom)..."
until rostopic list 2>/dev/null | grep -q "^/cmd_vel$" && rostopic list 2>/dev/null | grep -q "^/odom$"; do
    sleep 0.5
done
echo "Base driver active."

echo "[3/4] Launching Orbbec DaBai camera..."
roslaunch astra_camera dabai_u3.launch > /tmp/dabai_camera.log 2>&1 &

until rostopic list 2>/dev/null | grep -Eq "^/camera/(rgb|color)/image_raw$"; do
    sleep 0.5
done

echo "Camera driver active."
if timeout 5 rostopic echo -n 1 /imu > /dev/null 2>&1; then
    echo "IMU active (/imu publishing)."
else
    echo "Warning: no messages on /imu within 5s. Detected IMU topics:"
    rostopic list 2>/dev/null | grep -i imu || echo "  (none)"
fi

echo "[4/4] Running execution sequence..."
python3 -u "robot.py"