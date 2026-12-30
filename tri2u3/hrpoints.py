"""Hunter Rank points: Tri's points become the 3U / 3G points of the same rank.

Both games give a rank from points with the same kind of curve (data/hr_points.json, tools/gen_hr_points.py), but
the curves differ (3U needs more points per rank). A Tri hunter keeps the rank its points give in Tri and the same
share of the way to the next rank. In 3U the points only show once the game lets HR rise past the urgent quests
(story flag 731); until then HR comes from the port urgent quests and the points wait.
"""
from .datafiles import load_json

MAX_RANK = 999
U3_POINTS_MAX = 9999999          # cap of 3U's point adder (0x99c888; 3G the same)


def need(curve, n):
    """Points rank n starts at (Tri hunter_rank_points_get, 3U 0x998e8c)."""
    if n <= 0:
        return 0
    if n > MAX_RANK:
        return 10000000
    first = curve['first']
    if n <= len(first):
        return first[n - 1]
    base, pts = len(first), first[-1]
    for lim, per in curve['steps']:
        if n <= lim:
            return pts + per * (n - base)
        pts += per * (lim - base)
        base = lim
    return 10000000


def rank(curve, points):
    """The rank `points` reach (Tri get_hunter_rank_max)."""
    if points >= need(curve, MAX_RANK):
        return MAX_RANK
    n = 1
    while n < MAX_RANK and need(curve, n + 1) <= points:
        n += 1
    return n


def tri_to_u3(points):
    """(3U points, Tri rank) for Tri `points`: the 3U points of the same rank and the same share towards the next."""
    c = load_json('hr_points.json')
    tri, u3 = c['tri'], c['u3']
    r = rank(tri, points)
    if r >= MAX_RANK:
        out = need(u3, MAX_RANK)
    else:
        lo, hi = need(tri, r), need(tri, r + 1)
        a, b = need(u3, r), need(u3, r + 1)
        out = a + (points - lo) * (b - a) // (hi - lo)
    return min(out, U3_POINTS_MAX), r
