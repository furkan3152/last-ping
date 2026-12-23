"""Kilometres around a point, and a hash of what is inside a set of arrays."""

import hashlib

import numpy as np

EARTH_KM = 6371.0


def offset_km(lat0, lon0, lat, lon):
    """East and north distance (km) from a start point, true in length and bearing."""
    p0, p = np.radians(lat0), np.radians(lat)
    dl = np.radians((np.asarray(lon, float) - lon0 + 180.0) % 360.0 - 180.0)
    h = np.sin((p - p0) / 2) ** 2 + np.cos(p0) * np.cos(p) * np.sin(dl / 2) ** 2
    dist = 2 * EARTH_KM * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))
    y = np.sin(dl) * np.cos(p)
    x = np.cos(p0) * np.sin(p) - np.sin(p0) * np.cos(p) * np.cos(dl)
    r = np.hypot(x, y)
    unit = np.where(r > 0, dist / np.where(r > 0, r, 1.0), 0.0)
    return y * unit, x * unit


def move_km(lat0, lon0, east, north):
    """The place reached by going `east` and `north` km from a start point."""
    p0 = np.radians(lat0)
    east, north = np.asarray(east, float), np.asarray(north, float)
    d = np.hypot(east, north)
    c = d / EARTH_KM
    safe = np.where(d > 0, d, 1.0)
    p = np.arcsin(np.clip(np.cos(c) * np.sin(p0) + north / safe * np.sin(c) * np.cos(p0), -1, 1))
    dl = np.arctan2(east / safe * np.sin(c), np.cos(p0) * np.cos(c) - north / safe * np.sin(p0) * np.sin(c))
    lon = (np.asarray(lon0, float) + np.degrees(dl) + 180.0) % 360.0 - 180.0
    return np.degrees(p), lon


def content_hash(arrays):
    """SHA-256 of names, types, shapes and values. File format and order do not matter."""
    h = hashlib.sha256()
    for name in sorted(arrays):
        a = np.asarray(arrays[name])
        if a.dtype.kind in "OU":
            body = "\x00".join(str(v) for v in a.ravel()).encode()
            kind = "text"
        else:
            a = a.astype(a.dtype.newbyteorder("<"))
            body = np.ascontiguousarray(a).tobytes()
            kind = a.dtype.str
        h.update(f"{name}|{kind}|{a.shape}|{len(body)}|".encode())
        h.update(body)
    return h.hexdigest()
