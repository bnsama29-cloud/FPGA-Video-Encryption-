"""PynqBackend (paper-2 board driver) against a fake of pynq: Overlay, AXI DMA channels and cacheable buffers.

The fake keeps a separate "device memory" behind every buffer: the DMA reads input from it and writes packets into
it, and the ARM side only sees them through flush() / invalidate(), as on the Zynq. The encryptor behind the fake
DMA is MockBackend (the golden model). So a driver that forgets a cache operation, loses a packet, stops the receive
channel mid-transfer or re-arms a busy channel fails here before the first board run.
"""
import sys
import types

import numpy as np
import pytest

from neuro import vectors as V
from system.board.neuro import nv_driver as D
from system.board.neuro import nv_first_contact as FC


class Buf(np.ndarray):
    """A cacheable PYNQ buffer: CPU view (this array) and device memory (root._dev) differ until flush/invalidate."""

    def __array_finalize__(self, obj):
        self._root = getattr(obj, "_root", None)

    def _off(self):
        return (self.__array_interface__["data"][0] - self._root.__array_interface__["data"][0]) // self.itemsize

    def flush(self):
        o = self._off()
        self._root._dev[o:o + len(self)] = np.asarray(self)

    def invalidate(self):
        o = self._off()
        np.copyto(np.asarray(self), self._root._dev[o:o + len(self)])


def allocate(shape, dtype):
    b = np.zeros(shape, dtype).view(Buf)
    b._root = b
    b._dev = np.full(shape, 0xDEADBEEF, dtype)          # device memory starts different from the CPU view
    return b


class Chan:
    def __init__(self, dev, send):
        self.dev, self.send, self.busy, self.buf = dev, send, False, None

    def transfer(self, buf):
        if buf.nbytes > D.PynqBackend.DMA_MAX_BYTES:           # what pynq raises above the buffer length width
            raise ValueError(f"Transferred array is {buf.nbytes} bytes, which exceeds the maximum DMA buffer size")
        if self.busy:
            raise RuntimeError("DMA channel not idle")      # what pynq raises on a busy channel
        if self.send:
            o = buf._off()
            words = buf._root._dev[o:o + len(buf)].copy()    # the DMA reads memory, not the CPU cache
            self.dev.m.out += self.dev.m.enc.push(words)
        else:
            self.busy, self.buf = True, buf

    @property
    def idle(self):
        if self.send:
            return True
        if self.busy and self.dev.m.out:                    # a packet is ready: the transfer completes (tlast)
            p = np.frombuffer(self.dev.m.out.pop(0), dtype="<u4")
            o = self.buf._off()
            self.buf._root._dev[o:o + len(p)] = p
            self.dev.length = 4 * len(p)
            self.busy = False
        return not self.busy

    def wait(self):
        if not self.idle:
            raise AssertionError("wait() on a busy channel: pynq would block forever (paper-1 bug #32)")

    def stop(self):
        raise AssertionError("receive channel stopped mid-transfer")


class Dev:
    def __init__(self):
        self.m = D.MockBackend()
        self.length = 0
        dev = self

        class Mmio:
            def read(self, a):
                return dev.length if a == 0x58 else 0
        self.dma = types.SimpleNamespace(sendchannel=Chan(self, True), recvchannel=Chan(self, False), mmio=Mmio())
        self.nv = types.SimpleNamespace(read=self.m.read, write=self.m.write)


def fake_module():
    """A fresh pynq stand-in: every Overlay() is a freshly loaded bitstream (a new device)."""
    mod = types.ModuleType("pynq")

    def overlay(path):
        dev = Dev()
        return types.SimpleNamespace(nv=dev.nv, dma=dev.dma)
    mod.Overlay = overlay
    mod.allocate = allocate
    mod.Clocks = types.SimpleNamespace(fclk0_mhz=100.0)
    return mod


@pytest.fixture
def fake_pynq(monkeypatch):
    monkeypatch.setitem(sys.modules, "pynq", fake_module())


@pytest.mark.parametrize("case", V.cases(), ids=lambda c: c.name)
def test_every_first_contact_case_is_bit_exact_through_the_pynq_backend(fake_pynq, tmp_path, case):
    ip = D.NvIP(D.PynqBackend(tmp_path / "nv.bit", max_words=64, max_packet_bytes=4096, quiet_s=0.0))
    ok, msg = FC.run_case(ip, case)
    assert ok, f"{case.name}: {msg}"


def test_missing_cache_operations_are_caught(fake_pynq, tmp_path):
    """The fake must fail a driver without flush / invalidate, or the test above proves nothing."""
    case = next(c for c in V.cases() if c.name == "dvsgesture_v3")
    for method in ("flush", "invalidate"):
        orig = getattr(Buf, method)
        setattr(Buf, method, lambda self: None)
        try:
            ip = D.NvIP(D.PynqBackend(tmp_path / "nv.bit", max_words=64, max_packet_bytes=4096, quiet_s=0.0))
            ok, msg = FC.run_case(ip, case)
        finally:
            setattr(Buf, method, orig)
        assert not ok, f"no {method}: still bit-exact ({msg})"


def test_pl_busy_rate_excludes_input_gaps():
    from system.board.neuro.nv_replay import pl_busy_rate
    c = {"WORDS_IN": 800, "CYCLES": 2000, "IN_WAIT": 1000}
    assert pl_busy_rate(c, 100.0) == pytest.approx(800 * 100e6 / 1000)       # 0.8 words/clk at 100 MHz
    assert pl_busy_rate({**c, "IN_WAIT": 0xFFFFFFFF}, 100.0) is None           # saturated: not reported
    assert pl_busy_rate({**c, "CYCLES": 0}, 100.0) is None


def test_push_does_not_wait_for_quiet(fake_pynq, tmp_path, monkeypatch):
    """A fixed quiet wait per push capped the replay at one chunk per quiet_s; push must not call _collect."""
    b = D.PynqBackend(tmp_path / "nv.bit", max_words=64, max_packet_bytes=4096, quiet_s=10.0)
    ip = D.NvIP(b)
    case = next(c for c in V.cases() if c.name == "dvsgesture_v3")
    ref = V.run_model(case)
    s0 = ref["initial"]
    ip.configure(V.subkeys_for(s0["epoch"]), s0["sid"], FC.cfg_of(s0), s0["ctr0"])
    monkeypatch.setattr(b, "_collect", lambda out: (_ for _ in ()).throw(AssertionError("push waited")))
    ip.push(np.array(ref["steps"][0]["words"], np.uint32))


def test_buffers_fit_one_dma_transfer(fake_pynq, tmp_path):
    """Bug #86: the default input buffer (1 << 22 words = 16 MiB) exceeded the 2^23 - 1 byte DMA transfer limit
    (c_sg_length_width 23), so a push of more than 2 Mi words would have failed on the board."""
    b = D.PynqBackend(tmp_path / "nv.bit")
    got = 4 * len(b.inbuf)
    assert got <= D.PynqBackend.DMA_MAX_BYTES, f"input buffer {got} B, limit {D.PynqBackend.DMA_MAX_BYTES} B"
    with pytest.raises(ValueError, match="exceeds one DMA transfer"):
        D.PynqBackend(tmp_path / "nv.bit", max_words=1 << 22)


def test_tcl_length_width_matches_driver_limit():
    """The driver's limit must follow the block design's DMA length register width."""
    import re
    from pathlib import Path
    tcl = (Path(D.__file__).with_name("block_design_neuro.tcl")).read_text()
    w = int(re.search(r"c_sg_length_width \{(\d+)\}", tcl).group(1))
    assert (1 << w) - 1 == D.PynqBackend.DMA_MAX_BYTES, f"tcl width {w}, driver limit {D.PynqBackend.DMA_MAX_BYTES}"


def test_first_contact_runs_every_case_on_one_loaded_bitstream(fake_pynq, tmp_path):
    """Board run 16 Dec 2026 (TESTING bug #91): the first case passed, the second was refused with REWIND, because
    SOFT_RST keeps LAST_SID / LAST_CTR and the cases reuse SIDs. run_all reloads the bitstream (power-on reset)
    between cases; without that the same failure must show here, or this test proves nothing."""
    ip = D.NvIP(D.PynqBackend(tmp_path / "nv.bit", max_words=64, max_packet_bytes=4096, quiet_s=0.0))
    res = FC.run_all(ip)
    bad = [(n, r["detail"]) for n, r in res.items() if not r["pass"]]
    assert not bad, f"first failing case: {bad[0]}"
    ip = D.NvIP(D.PynqBackend(tmp_path / "nv.bit", max_words=64, max_packet_bytes=4096, quiet_s=0.0))
    ip.power_on_reset = lambda: None
    with pytest.raises(D.ConfigError, match="REWIND"):
        FC.run_all(ip)


def test_mock_soft_reset_keeps_last_sid_like_the_rtl():
    """nv_axil_regs.v: LAST_SID / LAST_CTR survive SOFT_RST and are cleared only by por."""
    case = next(c for c in V.cases() if c.name == "dvsgesture_v0")
    ip = D.NvIP(D.MockBackend())
    ok, msg = FC.run_case(ip, case)
    assert ok, msg
    with pytest.raises(D.ConfigError, match="REWIND"):
        FC.run_case(ip, case)                              # SOFT_RST + the same SID and CTR0: refused
    ip.power_on_reset()
    ok, msg = FC.run_case(ip, case)
    assert ok, f"after power-on reset: {msg}"


def _synthetic_run(backend):
    """nv_replay's max-rate path on a backend: one push of the whole synthetic recording, then FLUSH."""
    import argparse
    import hashlib
    from neuro import keys
    from neuro.sender import Config, Encryptor
    from system.board.neuro import nv_replay as R
    words, geom, _ = R.load(argparse.Namespace(synthetic=True, T=1024))
    sk = keys.subkeys(hashlib.sha256(b"neuro-exp-master-0").digest()[:16], 1, 1, 0)
    sid = keys.session_id(1, 1, 0)
    cfg = Config(3, 6, 1024, geom)
    ip = D.NvIP(backend)
    ip.configure(sk, sid, cfg)
    got = ip.push(words) + ip.flush()
    enc = Encryptor(sk, sid, cfg)
    return got, enc.push(words) + enc.flush()


def test_max_rate_push_through_the_receive_ring(fake_pynq, tmp_path, monkeypatch):
    """Bug #94: one push of a whole recording (many packets, the ring wrapping several times) is bit-exact, and the
    ring is invalidated once per push / drain / wrap, not once per packet."""
    calls = []
    orig = Buf.invalidate
    monkeypatch.setattr(Buf, "invalidate", lambda self: (calls.append(len(self)), orig(self))[1])
    b = D.PynqBackend(tmp_path / "nv.bit", max_words=4096, max_packet_bytes=4096, ring_bytes=3 * 4096, quiet_s=0.0)
    got, ref = _synthetic_run(b)
    assert len(got) == len(ref) > 100
    i = next((k for k, (g, e) in enumerate(zip(got, ref)) if g != e), None)
    assert i is None, f"first mismatch at packet {i}"
    assert len(calls) < len(ref) / 4, f"{len(calls)} invalidates for {len(ref)} packets"
