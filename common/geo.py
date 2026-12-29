"""Simplify shapes for the maps."""

import math


def simplify(points: list[tuple[int, int]], tolerance: float) -> list[tuple[int, int]]:
    """Douglas-Peucker."""
    if len(points) < 3:
        return points
    (ax, ay), (bx, by) = points[0], points[-1]
    length = math.hypot(bx - ax, by - ay)
    away = [math.hypot(x - ax, y - ay) if not length else abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / length for x, y in points]
    far = max(range(len(points)), key=away.__getitem__)
    if away[far] <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[:far + 1], tolerance)[:-1] + simplify(points[far:], tolerance)


def simplify_ring(points: list[tuple[int, int]], tolerance: float) -> list[tuple[int, int]]:
    middle = len(points) // 2
    if middle <= 1:
        return points
    return simplify(points[: middle + 1], tolerance)[:-1] + simplify(points[middle:], tolerance)
