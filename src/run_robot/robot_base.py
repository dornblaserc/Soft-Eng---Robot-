import math
import threading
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

        self._lock = threading.Lock()
        self._odom = None           # (raw_x, raw_y, raw_yaw, timestamp)
        self._prev_raw_odom = None  # (raw_x, raw_y, raw_yaw)
        self._imu_yaw = None        # float (rad)
        self._imu_t = None          # timestamp

        self.x = 0.0
        self.y = 0.0
        self._origin_yaw = None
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

        self.reset_origin()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False

    def _imu_cb(self, msg):
        now = time.monotonic()
        q = msg.orientation
        norm_sq = q.w * q.w + q.x * q.x + q.y * q.y + q.z * q.z
        with self._lock:
            if msg.orientation_covariance[0] >= 0.0 and norm_sq > 1e-6:
                yaw = _quat_to_yaw(q)
            else:
                dt = (now - self._imu_t) if self._imu_t is not None else 0.0
                yaw = _norm_angle((self._imu_yaw or 0.0) + msg.angular_velocity.z * dt)
            self._imu_yaw = yaw
            self._imu_t = now

    def _odom_cb(self, msg):
        now = time.monotonic()
        p = msg.pose.pose.position
        odom_yaw = _quat_to_yaw(msg.pose.pose.orientation)
        with self._lock:
            if self._prev_raw_odom is not None:
                dx_o = p.x - self._prev_raw_odom[0]
                dy_o = p.y - self._prev_raw_odom[1]
                mid_odom_yaw = self._prev_raw_odom[2] + 0.5 * _norm_angle(
                    odom_yaw - self._prev_raw_odom[2]
                )
                ds = dx_o * math.cos(mid_odom_yaw) + dy_o * math.sin(mid_odom_yaw)

                curr_yaw = self._imu_yaw if self._imu_yaw is not None else odom_yaw
                if self._origin_yaw is None:
                    self._origin_yaw = curr_yaw
                rel_yaw = _norm_angle(curr_yaw - self._origin_yaw)

                self.x += ds * math.cos(rel_yaw)
                self.y += ds * math.sin(rel_yaw)

            self._prev_raw_odom = (p.x, p.y, odom_yaw)
            self._odom = (p.x, p.y, odom_yaw, now)

    def get_odom(self, max_age=1.0):
        with self._lock:
            odom = self._odom
        if odom is None or (time.monotonic() - odom[3]) > max_age:
            return None
        return odom[:3]

    def get_yaw(self, max_age=1.0):
        with self._lock:
            imu_yaw = self._imu_yaw
            imu_t = self._imu_t
        if imu_yaw is not None and imu_t is not None:
            if (time.monotonic() - imu_t) <= max_age:
                return imu_yaw
        odom = self.get_odom(max_age)
        return odom[2] if odom is not None else None

    def get_rel_yaw(self, max_age=1.0):
        curr_yaw = self.get_yaw(max_age)
        with self._lock:
            origin_yaw = self._origin_yaw
        if curr_yaw is None:
            return None
        if origin_yaw is None:
            return 0.0
        return _norm_angle(curr_yaw - origin_yaw)

    def get_position(self):
        with self._lock:
            x, y = self.x, self.y
        return (x, y, self.get_rel_yaw())

    def reset_origin(self):
        curr_yaw = self.get_yaw()
        with self._lock:
            self.x = 0.0
            self.y = 0.0
            self._origin_yaw = curr_yaw if curr_yaw is not None else 0.0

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

    def turn_to_rel_yaw(self, target_rel_yaw, speed=0.5, tol_deg=1.0, stop_condition=None):
        with self._lock:
            origin_yaw = self._origin_yaw
        if origin_yaw is None:
            return False
        return self.turn_to_yaw(
            _norm_angle(origin_yaw + target_rel_yaw),
            speed=speed,
            tol_deg=tol_deg,
            stop_condition=stop_condition,
        )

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

    def drive_to_point(self, target_x, target_y, speed=0.1, reverse=False, stop_condition=None):
        """Drive along a straight global segment from current (x, y) to (target_x, target_y)."""
        if speed <= 0:
            return False

        speed = min(abs(speed), self.max_linear)
        direction = -1.0 if reverse else 1.0
        start_x, start_y, _ = self.get_position()

        vx = target_x - start_x
        vy = target_y - start_y
        length = math.hypot(vx, vy)
        if length < 1e-3:
            return True

        ux = vx / length
        uy = vy / length
        line_heading = math.atan2(vy, vx)
        self.last_line_yaw = line_heading

        has_odom = self.get_odom() is not None
        est = length / speed
        timeout = (est * 1.6 + 1.5) if has_odom else est

        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break

                elapsed = time.monotonic() - t0
                x, y, rel_yaw = self.get_position()

                rx = x - start_x
                ry = y - start_y
                s = rx * ux + ry * uy
                cte = -rx * uy + ry * ux

                if self.get_odom() is not None:
                    if s >= length:
                        done = True
                        break
                    if elapsed >= timeout:
                        break
                elif elapsed >= timeout:
                    done = True
                    break

                if rel_yaw is not None:
                    travel_yaw = _norm_angle(rel_yaw + math.pi) if reverse else rel_yaw
                    phi = _norm_angle(travel_yaw - line_heading)
                    desired_phi = _clamp(
                        -math.atan(self.cte_kp * cte),
                        self.max_approach_rad,
                    )
                    yaw_error = _norm_angle(phi - desired_phi)
                    angular_z = _clamp(-self.heading_kp * yaw_error, self.max_heading_corr)
                else:
                    angular_z = 0.0

                self.set_velocity(direction * speed, angular_z)
                rate.sleep()
        finally:
            self.stop()

        return done

    def go_to(self, distance, angle_deg=0.0, speed=0.1, turn_speed=0.5, reset_origin=True, stop_condition=None):
        """Set current pose as (0, 0), pivot by angle_deg, and drive to (d cos θ, d sin θ)."""
        if reset_origin:
            self.reset_origin()

        start_x, start_y, start_rel_yaw = self.get_position()
        base_heading = start_rel_yaw if start_rel_yaw is not None else 0.0
        target_heading = _norm_angle(base_heading + math.radians(angle_deg))

        if abs(angle_deg) > 0.5:
            ok = (
                self.turn_to_rel_yaw(target_heading, speed=turn_speed, stop_condition=stop_condition)
                if start_rel_yaw is not None
                else self.turn(angle_deg, speed=turn_speed, stop_condition=stop_condition)
            )
            if not ok:
                return False

        target_x = start_x + distance * math.cos(target_heading)
        target_y = start_y + distance * math.sin(target_heading)
        return self.drive_to_point(
            target_x,
            target_y,
            speed=speed,
            reverse=False,
            stop_condition=stop_condition,
        )

    def return_to_origin(self, speed=0.1, turn_speed=0.5, align_origin_yaw=True, stop_condition=None):
        """Reverse directly back to global (0, 0) and square up to the starting heading."""
        ok = self.drive_to_point(
            0.0,
            0.0,
            speed=speed,
            reverse=True,
            stop_condition=stop_condition,
        )
        if not ok:
            return False
        if align_origin_yaw:
            self.turn_to_rel_yaw(0.0, speed=turn_speed, stop_condition=stop_condition)
        return True

    def drive_forward(self, distance, speed=0.1, stop_condition=None):
        if distance <= 0:
            return False
        x, y, rel_yaw = self.get_position()
        heading = rel_yaw if rel_yaw is not None else 0.0
        tx = x + abs(distance) * math.cos(heading)
        ty = y + abs(distance) * math.sin(heading)
        return self.drive_to_point(tx, ty, speed=speed, reverse=False, stop_condition=stop_condition)

    def drive_backward(self, distance, speed=0.1, stop_condition=None):
        if distance == 0:
            return False
        x, y, rel_yaw = self.get_position()
        heading = rel_yaw if rel_yaw is not None else 0.0
        tx = x - abs(distance) * math.cos(heading)
        ty = y - abs(distance) * math.sin(heading)
        return self.drive_to_point(tx, ty, speed=speed, reverse=True, stop_condition=stop_condition)