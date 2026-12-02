#!/usr/bin/env python3
"""校验乒乓球发球视图的数据与可选的碰撞回放。坐标使用世界坐标米，x 正向指向发球方，z 向上。"""

import argparse
from bisect import bisect_left
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import sys


TIME_TOLERANCE = 1e-6
POSE_VECTORS = (
    "head", "neck", "ls", "rs", "le", "re", "lw", "rw", "lh", "rh",
    "lk", "rk", "la", "ra", "lt", "rt", "paddle", "grip", "brush",
    "palm", "palmDirection", "palmNormal",
)


class Invalid(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"重复 JSON 字段 {key!r}")
        result[key] = value
    return result


def reject_constant(value):
    raise Invalid(f"JSON 包含非有限数值 {value}")


class MotionScript(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.count = 0
        self.recording = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and "data-motion" in dict(attrs):
            self.count += 1
            self.recording = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.recording = False

    def handle_data(self, data):
        if self.recording:
            self.parts.append(data)


def read(path):
    data = Path(path).read_text(encoding="utf-8-sig")
    if path.suffix.lower() in (".html", ".htm"):
        parser = MotionScript()
        parser.feed(data)
        parser.close()
        require(parser.count == 1 and not parser.recording, "HTML 需要一个完整的 script[data-motion]")
        data = "".join(parser.parts)
    return obj(json.loads(data, object_pairs_hook=unique_object, parse_constant=reject_constant), str(path))


def obj(value, name):
    require(isinstance(value, dict), f"{name} 应为对象")
    return value


def sequence(value, name, count=None):
    require(isinstance(value, list), f"{name} 应为数组")
    if count is not None:
        require(len(value) == count, f"{name} 应有 {count} 项")
    return value


def number(value, name):
    require(isinstance(value, (int, float)) and not isinstance(value, bool), f"{name} 应为数值")
    require(math.isfinite(value), f"{name} 应为有限数值")
    return value


def vector(value, name, count=3):
    return tuple(number(x, f"{name}[{i}]") for i, x in enumerate(sequence(value, name, count)))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def difference(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def check_basis(value, name):
    a, b, c = [vector(axis, f"{name}[{i}]") for i, axis in enumerate(sequence(value, name, 3))]
    error = max(abs(dot(a, a) - 1), abs(dot(b, b) - 1), abs(dot(c, c) - 1),
                abs(dot(a, b)), abs(dot(a, c)), abs(dot(b, c)), math.dist(cross(a, b), c))
    require(error <= 1e-3, f"{name} 不是右手正交单位基")
    return a, b, c


def times_of(values, name):
    values = [number(v, f"{name}[{i}]") for i, v in enumerate(sequence(values, name))]
    require(len(values) >= 2, f"{name} 至少需要两个样本")
    require(all(a < b for a, b in zip(values, values[1:])), f"{name} 必须严格递增")
    return values


def anchor(times, t, name):
    i = bisect_left(times, t)
    choices = [j for j in (i - 1, i) if 0 <= j < len(times)]
    i = min(choices, key=lambda j: abs(times[j] - t))
    require(abs(times[i] - t) <= TIME_TOLERANCE, f"{name} 缺少精确的 {t:.9f} 秒样本")
    return i


def ball_at(times, positions, t):
    require(times[0] - TIME_TOLERANCE <= t <= times[-1] + TIME_TOLERANCE, "回放球样本未覆盖视图时间")
    right = bisect_left(times, t)
    if right == 0:
        return positions[0]
    if right == len(times):
        return positions[-1]
    left = right - 1
    fraction = (t - times[left]) / (times[right] - times[left])
    return tuple(x + (y - x) * fraction for x, y in zip(positions[left], positions[right]))


def event(flight, name):
    data = obj(flight, name)
    return number(data.get("time"), f"{name}.time"), vector(data.get("pos"), f"{name}.pos")


def close_position(actual, expected, tolerance, name):
    error = math.dist(actual, expected)
    require(error <= tolerance, f"{name} 坐标相差 {error * 1000:.3f} 毫米")


def native_trace(flight):
    rows = sequence(flight.get("ball"), "回放 ball")
    values = [vector(row, f"回放 ball[{i}]", 4) for i, row in enumerate(rows)]
    return times_of([t for t, *_ in values], "回放球时间"), [row[1:] for row in values]


def check_events(flight, radius, table_z, net_h, half_length, half_width, tolerance):
    bounces = sequence(flight.get("bounces"), "flight.bounces", 2)
    own, net, opponent = (event(data, name) for data, name in
                          zip((bounces[0], flight.get("net"), bounces[1]), ("一跳", "过网", "二跳")))
    require(own[1][0] > 0 > opponent[1][0], "一跳必须在本方半台，二跳必须在对方半台")
    for i, (data, (_, p)) in enumerate(zip(bounces, (own, opponent)), 1):
        require(abs(p[0]) <= half_length + tolerance and abs(p[1]) <= half_width + tolerance,
                f"第 {i} 次落台在台面之外")
        require(abs(p[2] - table_z - radius) <= tolerance, f"第 {i} 次落台高度不等于台高加球半径")
        if "before" in data or "after" in data:
            before = vector(data.get("before"), f"第 {i} 次落台前速度")
            after = vector(data.get("after"), f"第 {i} 次落台后速度")
            require(before[2] < 0 < after[2], f"第 {i} 次落台缺少向下到向上的速度变化")
    require(abs(net[1][0]) <= tolerance, "过网球心必须位于球网的 x=0 平面")
    clearance = number(flight["net"].get("clearance"), "flight.net.clearance")
    require(clearance > 0, "过网净空必须为正")
    require(abs(clearance - (net[1][2] - radius - table_z - net_h)) <= tolerance,
            "声明的过网净空与坐标不一致")
    return own, net, opponent, clearance


def check_contact(frame, contact, parameters, radius, tolerance):
    ball = frame["ball"]
    if "position" in contact:
        close_position(ball, vector(contact["position"], "触球球心"), tolerance, "触球球心")
    if "surfacePoint" in contact:
        surface = vector(contact["surfacePoint"], "拍面触点")
        require(abs(math.dist(ball, surface) - radius) <= tolerance, "拍面触点至球心的距离不等于球半径")
        if "normal" in contact:
            normal = vector(contact["normal"], "接触法向量")
            close_position(difference(ball, surface), tuple(radius * v for v in normal), tolerance, "触球法向")
    if "minimumAfterImpactSeparation" in contact:
        separation = number(contact["minimumAfterImpactSeparation"], "回放记录的撞击后最小间隙")
        require(separation > 0, "回放记录显示撞击窗口外仍有重叠")
    if "paddle" not in frame or not all(k in parameters for k in ("racketRadius", "rubberHalfThickness")):
        return None
    blade = number(parameters["racketRadius"], "racketRadius")
    rubber = number(parameters["rubberHalfThickness"], "rubberHalfThickness")
    require(blade > 0 and rubber >= 0, "无效的圆盘半径或胶层半厚")
    p = difference(ball, frame["paddle"])
    x, y, z = (dot(p, axis) for axis in frame["basis"])
    gap = math.hypot(max(0, math.hypot(x, y) - blade), max(0, abs(z) - rubber)) - radius
    require(abs(gap) <= tolerance, f"触球帧的球与拍面间隙为 {gap * 1000:.3f} 毫米")
    return gap


def audit(motion, replay, tolerance, min_clearance):
    times = times_of(motion.get("times"), "视图 times")
    points = sequence(motion.get("points"), "视图 points", len(times))
    tracked = {name for name in (*POSE_VECTORS, "basis") if any(name in obj(p, "姿态") for p in points)}
    require(("paddle" in tracked) == ("basis" in tracked), "球拍中心与拍面基须同时提供")
    for i, p in enumerate(points):
        p["ball"] = vector(p.get("ball"), f"points[{i}].ball")
        for name in sorted(tracked - {"basis"}):
            p[name] = vector(p.get(name), f"points[{i}].{name}")
        if "basis" in tracked:
            p["basis"] = check_basis(p.get("basis"), f"points[{i}].basis")

    nested = motion.get("flight")
    chosen = obj(nested if nested is not None else replay, "flight（嵌入数据或单独回放）")
    parameters = obj(chosen.get("parameters"), "flight.parameters")
    core = ("ballRadius", "tableHeight", "netHeight", "halfLength", "halfWidth")
    dimensions = [number(parameters.get(name), name) for name in core]
    require(all(v > 0 for v in dimensions), "球、球台和球网尺寸必须为正")
    events = check_events(chosen, *dimensions, tolerance)
    own, net, opponent, clearance = events
    require(clearance >= min_clearance, "过网净空低于指定阈值")
    hit = number(motion.get("hit"), "视图 hit")
    release = number(motion.get("release"), "视图 release")
    ordered = [release, hit, own[0], net[0], opponent[0]]
    require(all(a < b for a, b in zip(ordered, ordered[1:])), "离手、触球、一跳、过网、二跳必须严格按顺序发生")
    indexes = [anchor(times, t, "视图") for t in ordered]
    require(len(set(indexes)) == len(ordered), "多个事件不能共用一个视图样本")
    for i, ((_, position), name) in enumerate(zip(events[:3], ("一跳", "过网", "二跳")), 2):
        close_position(points[indexes[i]]["ball"], position, tolerance, name)

    if replay is not None:
        rt, rp = native_trace(replay)
        raw_events = check_events(replay, *dimensions, tolerance)
        for name, physical_time in (("release", release), ("hit", hit)):
            require(abs(number(replay.get(name), f"回放 {name}") - physical_time) <= TIME_TOLERANCE,
                    f"视图与回放的 {name} 时间冲突")
        for (t, p), (rt_event, rp_event) in zip(events[:3], raw_events[:3]):
            require(abs(t - rt_event) <= TIME_TOLERANCE, "视图和回放的台面或过网事件时间冲突")
            close_position(p, rp_event, tolerance, "视图与回放事件")
            close_position(rp[anchor(rt, rt_event, "回放")], rp_event, tolerance, "回放事件")
        for t in ordered[:2]:
            anchor(rt, t, "回放")
        for i, t in enumerate(times):
            close_position(points[i]["ball"], ball_at(rt, rp, t), tolerance, f"视图样本 {i} 与回放")

    gap = check_contact(points[indexes[1]], obj(chosen.get("contact", {}), "flight.contact"), parameters, dimensions[0], tolerance)
    if nested is not None and replay is not None:
        check_contact(points[indexes[1]], obj(replay.get("contact", {}), "回放 contact"), parameters, dimensions[0], tolerance)
    result = {
        "visualSamples": len(times),
        "releaseSeconds": release,
        "hitSeconds": hit,
        "firstBounceSeconds": own[0],
        "firstBounceXYMetres": own[1][:2],
        "netSeconds": net[0],
        "netClearanceCentimetres": clearance * 100,
        "secondBounceSeconds": opponent[0],
        "secondBounceXYMetres": opponent[1][:2],
        "visualEndSeconds": times[-1],
        "collisionReplayCompared": replay is not None,
    }
    if gap is not None:
        result["contactGapMillimetres"] = gap * 1000
    for key in ("topspinRps", "sidespinRps"):
        contact = chosen.get("contact", {})
        if key in contact:
            result[key] = number(contact[key], key)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("motion", type=Path, help="动画 HTML 或含 times、points 的 JSON")
    parser.add_argument("replay", type=Path, nargs="?", help="可选的碰撞回放 JSON")
    parser.add_argument("--tolerance-mm", type=float, default=.05, help="位置容差，默认 0.05 毫米")
    parser.add_argument("--min-clearance-mm", type=float, default=0., help="按任务指定过网净空下限")
    args = parser.parse_args()
    try:
        tolerance = number(args.tolerance_mm, "位置容差") / 1000
        minimum = number(args.min_clearance_mm, "净空下限") / 1000
        require(tolerance > 0 and minimum >= 0, "位置容差必须为正，净空下限必须为非负数")
        findings = audit(read(args.motion), read(args.replay) if args.replay else None, tolerance, minimum)
    except (OSError, UnicodeError, ValueError, OverflowError) as exc:
        parser.exit(1, f"校验失败：{exc}\n")
    print(json.dumps(findings, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
