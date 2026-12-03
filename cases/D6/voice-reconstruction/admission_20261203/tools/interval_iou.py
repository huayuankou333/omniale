"""Intersection over union of half-open intervals in the same time base."""
from math import isfinite


def merged(spans):
    result = []
    for start, stop in sorted(spans):
        if not all(type(x) in (int, float) and isfinite(x) for x in (start, stop)) or start < 0 or stop <= start:
            raise ValueError(f'Invalid half-open interval {(start, stop)}')
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(result[-1][1], stop))
        else:
            result.append((start, stop))
    return result


def clip(spans, left, right):
    return [(max(a, left), min(b, right)) for a, b in spans if max(a, left) < min(b, right)]


def interval_iou(reference, observed):
    first, second = merged(reference), merged(observed)
    both = 0.0
    i = j = 0
    while i < len(first) and j < len(second):
        a, b = first[i]
        c, d = second[j]
        both += max(0, min(b, d) - max(a, c))
        if b <= d:
            i += 1
        else:
            j += 1
    union = sum(b - a for a, b in first + second) - both
    return both / union if union else 0.0
