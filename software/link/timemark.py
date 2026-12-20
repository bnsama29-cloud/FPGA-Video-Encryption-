"""Authenticated capture time and event markers for every frame (journal idea X36; docs/INTERFACES.md §10).

Why: the link's latency so far uses the time stamp in the UDP fragment header (software/link/wire.py), which an
attacker on the path can change freely, and the JPEG carries no time at all. For evidence video (and to line
the video up with other sensor data, as RTP/RTCP sender reports do for streaming) the capture time must be
tamper-evident and bound to the exact frame it describes. RTP time stamps are not authenticated in plain RTP
and are only as good as SRTP's tag; C2PA signs whole files, not each live frame.

What: one APP12 segment ("SJTM") that the ARM adds after the frame is complete (after the E5 shuffle, before the
size padding), so the frame bytes the FPGA and the golden model produce are unchanged and any JPEG viewer skips
it. It holds the capture time (Unix microseconds on the sender's clock), the clock source (free-running, NTP,
PTP, GPS: the receiver can judge how far to trust it) and up to 8 event markers (operator mark, rekey, mode
change, alarm, external sensor). Each marker has a sequence number and its age in ms at this frame's capture,
and the sender repeats it on every frame until the receiver's authenticated feedback shows that a frame
carrying it arrived (at most sender.timemark_repeat frames), so a lost or attacked frame does not lose the
event, and the receiver still knows its exact time (it keeps the first copy by sequence number).
Its tag is

    Ascon-MAC(K_tm, nonce(session_id, frame_ctr, 1), AD = segment bytes before the tag || frame tag)
    K_tm = Ascon-MAC(K, nonce(0, 0, 0), "SJ capture time mark")

with K the frame's own key (the one that verifies the frame). So the mark cannot be moved to another frame (the
frame tag is in its AD and the frame counter in its nonce), nor replayed, nor edited; K_tm is a separate key
like the E5 shuffle key, so no (key, nonce) pair of the frame is reused.
"""
import functools
import hmac
import struct

from model import ascon
from model.container import parse_jpeg

APP12 = 0xEC
IDENT = b"SJTM"
VERSION = 1
TAG_LEN = 16
MAX_MARKERS = 8
CLOCK = {"free": 0, "ntp": 1, "ptp": 2, "gps": 3}
KIND = {"operator": 1, "rekey": 2, "mode": 3, "alarm": 4, "sensor": 5}
KIND_NAME = {v: k for k, v in KIND.items()}
CLOCK_NAME = {v: k for k, v in CLOCK.items()}


@functools.lru_cache(maxsize=16)
def _mark_key(key):
    return ascon.mac(key, ascon.make_nonce(0, 0, 0), b"SJ capture time mark")


def mark_key(key):
    """K_tm for frame key K (cached: one derivation per key epoch, not per frame)."""
    return _mark_key(bytes(key))


MARKER = struct.Struct(">BBIH")      # kind, sequence number, value, age in ms (event -> this frame's capture)


def _body(capture_us, clock, markers):
    """markers: (kind, value) or (kind, value, seq, age_ms) tuples."""
    if len(markers) > MAX_MARKERS:
        raise ValueError(f"at most {MAX_MARKERS} markers per frame")
    b = IDENT + bytes([VERSION, clock]) + struct.pack(">Q", capture_us) + bytes([len(markers)])
    for m in markers:
        kind, value, seq, age = (tuple(m) + (0, 0))[:4]
        b += MARKER.pack(kind, seq & 0xFF, value & 0xFFFFFFFF, max(0, min(0xFFFF, int(age))))
    return b


def make_segment(key, session_id, frame_ctr, frame_tag, capture_us, clock=0, markers=()):
    """APP12 payload (without the FF EC length header)."""
    body = _body(capture_us, clock, list(markers))
    tag = ascon.mac(mark_key(key), ascon.make_nonce(session_id, frame_ctr, 1), body + bytes(frame_tag))
    return body + tag


def _header_segments(jpeg):
    """[(start, end, marker)] of the segments between SOI and SOS (each with its FF xx and length)."""
    if jpeg[:2] != b"\xff\xd8":
        raise ValueError("not a JPEG")
    pos, out = 2, []
    while pos + 4 <= len(jpeg) and jpeg[pos] == 0xFF:
        m = jpeg[pos + 1]
        n = int.from_bytes(jpeg[pos + 2:pos + 4], "big")
        out.append((pos, pos + 2 + n, m))
        if m == 0xDA:
            break
        pos += 2 + n
    return out


def attach(jpeg, key, capture_us, clock=0, markers=()):
    """The frame with its time mark inserted after APP0 (JFIF stays the first segment)."""
    p = parse_jpeg(jpeg)
    sec = p.secure()
    if sec is None:
        raise ValueError("frame has no secure segment")
    _, _, sid, ctr, ftag = sec
    seg = make_segment(key, sid, ctr, ftag, capture_us, clock, markers)
    segs = _header_segments(jpeg)
    at = segs[0][1] if segs and segs[0][2] == 0xE0 else 2
    return jpeg[:at] + b"\xff" + bytes([APP12]) + (len(seg) + 2).to_bytes(2, "big") + seg + jpeg[at:]


def split(jpeg):
    """(frame without the mark, mark payload or None). The frame is then byte-identical to what the sender's
    encoder produced (plus any size padding), so receive_frame / verify_frame see the usual bytes."""
    try:
        segs = _header_segments(jpeg)
    except ValueError:
        return jpeg, None
    for s, e, m in segs:
        if m == APP12 and jpeg[s + 4:s + 8] == IDENT:
            return jpeg[:s] + jpeg[e:], bytes(jpeg[s + 4:e])
    return jpeg, None


def parse(payload):
    """dict(version, clock, capture_us, markers=[(kind, seq, value, age_ms)], body, tag) or raises ValueError."""
    if len(payload) < 15 + TAG_LEN or payload[:4] != IDENT or payload[4] != VERSION:
        raise ValueError("not a version-1 time mark")
    n, k = payload[14], MARKER.size
    if n > MAX_MARKERS or len(payload) != 15 + k * n + TAG_LEN:
        raise ValueError("time mark length does not match its marker count")
    markers = [MARKER.unpack(payload[15 + k * i:15 + k * (i + 1)]) for i in range(n)]
    return dict(version=payload[4], clock=payload[5], capture_us=struct.unpack(">Q", payload[6:14])[0],
                markers=markers, body=payload[:-TAG_LEN], tag=payload[-TAG_LEN:])


def verify(payload, key, session_id, frame_ctr, frame_tag):
    """The parsed mark if its tag is right for this frame, else None."""
    try:
        d = parse(payload)
    except ValueError:
        return None
    exp = ascon.mac(mark_key(key), ascon.make_nonce(session_id, frame_ctr, 1), d["body"] + bytes(frame_tag))
    return d if hmac.compare_digest(exp, d["tag"]) else None


def describe(d):
    """JSON-friendly form for telemetry and the timeline export."""
    return dict(capture_us=d["capture_us"], clock=CLOCK_NAME.get(d["clock"], str(d["clock"])),
                markers=[dict(kind=KIND_NAME.get(k, str(k)), seq=s, value=v, time_us=d["capture_us"] - 1000 * age)
                         for k, s, v, age in d["markers"]])
