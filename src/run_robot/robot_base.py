import math
import time

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu


def _clamp(val, limit):
    return max(-limit, min(limit, float(val)))


def _norm_angle(a):
    return math.atan2(math.sin(a), math.cos(a))


def _quat_to_yaw(q):
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z),
    )


class LimoBase:
    def __init__(
        self,
        cmd_topic="/cmd_vel",
        odom_topic="/odom",
        imu_topic="/imu",
        rate_hz=20,
        heading_kp=2.0,
        cte_kp=2.5,
        max_heading_corr=0.5,
        max_approach_deg=25.0,
        turn_kp=1.8,
        min_turn_speed=0.25,
        max_linear=0.5,
        max_angular=1.5,
    ):
        self.rate_hz = rate_hz
        self.heading_kp = float(heading_kp)
        self.cte_kp = float(cte_kp)
        self.max_heading_corr = abs(float(max_heading_corr))
        self.max_approach_rad = math.radians(abs(float(max_approach_deg)))
        self.turn_kp = float(turn_kp)
        self.min_turn_speed = abs(float(min_turn_speed))
        self.max_linear = abs(max_linear)
        self.max_angular = abs(max_angular)

        self._odom = None       # (x, y, yaw, timestamp)
        self._imu_yaw = None    # float (rad)
        self._imu_t = None      # timestamp
        self.last_line_yaw = None

        self.cmd_pub = rospy.Publisher(cmd_topic, Twist, queue_size=1)
        self.odom_sub = rospy.Subscriber(odom_topic, Odometry, self._odom_cb, queue_size=1)
        self.imu_sub = rospy.Subscriber(imu_topic, Imu, self._imu_cb, queue_size=1)
        rospy.on_shutdown(self.stop)

        deadline = time.monotonic() + 3.0
        while not rospy.is_shutdown():
            ready = (
                self.cmd_pub.get_num_connections() > 0
                and self._odom is not None
                and self._imu_yaw is not None
            )
            if ready or time.monotonic() >= deadline:
                break
            rospy.sleep(0.05)

        if self._imu_yaw is None:
            rospy.logwarn("LimoBase: /imu not received; falling back to /odom yaw.")
        if self._odom is None:
            rospy.logwarn("LimoBase: /odom not received; falling back to timed distance.")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False

    def _odom_cb(self, msg):
        p = msg.pose.pose.position
        yaw = _quat_to_yaw(msg.pose.pose.orientation)
        self._odom = (p.x, p.y, yaw, time.monotonic())

    def _imu_cb(self, msg):
        now = time.monotonic()
        q = msg.orientation
        norm_sq = q.w * q.w + q.x * q.x + q.y * q.y + q.z * q.z
        if msg.orientation_covariance[0] >= 0.0 and norm_sq > 1e-6:
            yaw = _quat_to_yaw(q)
        else:
            dt = (now - self._imu_t) if self._imu_t is not None else 0.0
            yaw = _norm_angle((self._imu_yaw or 0.0) + msg.angular_velocity.z * dt)
        self._imu_yaw = yaw
        self._imu_t = now

    def get_odom(self, max_age=1.0):
        odom = self._odom
        if odom is None or (time.monotonic() - odom[3]) > max_age:
            return None
        return odom[:3]

    def get_yaw(self, max_age=1.0):
        if self._imu_yaw is not None and self._imu_t is not None:
            if (time.monotonic() - self._imu_t) <= max_age:
                return self._imu_yaw
        odom = self.get_odom(max_age)
        return odom[2] if odom is not None else None

    def set_velocity(self, linear_x=0.0, angular_z=0.0):
        msg = Twist()
        msg.linear.x = _clamp(linear_x, self.max_linear)
        msg.angular.z = _clamp(angular_z, self.max_angular)
        try:
            self.cmd_pub.publish(msg)
        except rospy.ROSException:
            pass

    def stop(self):
        zero = Twist()
        for i in range(4):
            try:
                self.cmd_pub.publish(zero)
            except rospy.ROSException:
                break
            if i < 3:
                time.sleep(0.05)

    def turn_to_yaw(self, target_yaw, speed=0.5, tol_deg=1.0, stop_condition=None):
        start_yaw = self.get_yaw()
        if start_yaw is None:
            return False

        max_wz = min(abs(speed), self.max_angular)
        min_wz = min(self.min_turn_speed, max_wz)
        tol_rad = math.radians(abs(tol_deg))

        init_err = abs(_norm_angle(target_yaw - start_yaw))
        timeout = (init_err / max(min_wz, 0.1)) * 2.0 + 1.5

        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break

                curr_yaw = self.get_yaw()
                if curr_yaw is None or (time.monotonic() - t0) >= timeout:
                    break

                err = _norm_angle(target_yaw - curr_yaw)
                if abs(err) <= tol_rad:
                    done = True
                    break

                wz = _clamp(self.turn_kp * err, max_wz)
                if abs(wz) < min_wz:
                    wz = math.copysign(min_wz, err)

                self.set_velocity(0.0, wz)
                rate.sleep()
        finally:
            self.stop()

        return done

    def turn(self, angle_deg, speed=0.5, stop_condition=None):
        if angle_deg == 0 or speed <= 0:
            return False

        start_yaw = self.get_yaw()
        if start_yaw is not None:
            target_yaw = _norm_angle(start_yaw + math.radians(angle_deg))
            return self.turn_to_yaw(target_yaw, speed=speed, stop_condition=stop_condition)

        direction = 1.0 if angle_deg > 0 else -1.0
        wz = min(abs(speed), self.max_angular)
        duration = math.radians(abs(angle_deg)) / wz
        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break
                if (time.monotonic() - t0) >= duration:
                    done = True
                    break
                self.set_velocity(0.0, direction * wz)
                rate.sleep()
        finally:
            self.stop()

        return done

    def drive(self, distance, speed=0.1, target_yaw=None, stop_condition=None):
        if distance == 0 or speed <= 0:
            return False

        direction = 1.0 if distance > 0 else -1.0
        target = abs(distance)
        speed = min(abs(speed), self.max_linear)

        prev_odom = self.get_odom()
        start_yaw = self.get_yaw()
        line_yaw = start_yaw if target_yaw is None else target_yaw
        self.last_line_yaw = line_yaw

        est = target / speed
        timeout = (est * 1.5 + 1.0) if prev_odom is not None else est

        s = 0.0    # distance traveled along the virtual line
        cte = 0.0  # perpendicular cross-track error (+ = left of line)
        t0 = time.monotonic()
        prev_t = t0
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break

                now = time.monotonic()
                dt = now - prev_t
                prev_t = now
                elapsed = now - t0

                curr_odom = self.get_odom()
                if prev_odom is not None and curr_odom is not None:
                    dx_o = curr_odom[0] - prev_odom[0]
                    dy_o = curr_odom[1] - prev_odom[1]
                    mid_yaw = prev_odom[2] + 0.5 * _norm_angle(curr_odom[2] - prev_odom[2])
                    ds = dx_o * math.cos(mid_yaw) + dy_o * math.sin(mid_yaw)
                    prev_odom = curr_odom
                else:
                    ds = direction * speed * dt

                curr_yaw = self.get_yaw()
                if line_yaw is not None and curr_yaw is not None:
                    phi = _norm_angle(curr_yaw - line_yaw)
                    s += ds * math.cos(phi)
                    cte += ds * math.sin(phi)

                    desired_phi = _clamp(
                        -direction * math.atan(self.cte_kp * cte),
                        self.max_approach_rad,
                    )
                    yaw_error = _norm_angle(phi - desired_phi)
                    angular_z = _clamp(-self.heading_kp * yaw_error, self.max_heading_corr)
                else:
                    s += ds
                    angular_z = 0.0

                if prev_odom is not None:
                    if direction * s >= target:
                        done = True
                        break
                    if elapsed >= timeout:
                        break
                elif elapsed >= timeout:
                    done = True
                    break

                self.set_velocity(direction * speed, angular_z)
                rate.sleep()
        finally:
            self.stop()

        return done

    def go_to(self, distance, angle_deg=0.0, speed=0.1, turn_speed=0.5, stop_condition=None):
        """Treat current pose as (0, 0): pivot by angle_deg, then track that virtual line for distance (m)."""
        start_yaw = self.get_yaw()
        target_yaw = (
            _norm_angle(start_yaw + math.radians(angle_deg))
            if start_yaw is not None
            else None
        )

        if abs(angle_deg) > 0.5:
            ok = (
                self.turn_to_yaw(target_yaw, speed=turn_speed, stop_condition=stop_condition)
                if target_yaw is not None
                else self.turn(angle_deg, speed=turn_speed, stop_condition=stop_condition)
            )
            if not ok:
                return False

        return self.drive(distance, speed=speed, target_yaw=target_yaw, stop_condition=stop_condition)

    def drive_forward(self, distance, speed=0.1, target_yaw=None, stop_condition=None):
        if distance <= 0:
            return False
        return self.drive(abs(distance), speed=speed, target_yaw=target_yaw, stop_condition=stop_condition)

    def drive_backward(self, distance, speed=0.1, target_yaw=None, stop_condition=None):
        if distance == 0:
            return False
        return self.drive(-abs(distance), speed=speed, target_yaw=target_yaw, stop_condition=stop_condition)