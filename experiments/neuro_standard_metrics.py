"""N18: the standard encryption metrics of image and video encryption papers, for the event levels V1-V4.

Usage:
    python experiments/neuro_standard_metrics.py [--dataset dvsgesture --data <root>] [--limit 24] [--quick]

Reviewers of encryption papers expect key space, key sensitivity, NPCR/UACI, entropy and adjacent-pixel
correlation. They were designed for schemes that scramble every pixel of an image; here the "image" is the event
count image that a keyless observer accumulates from the extracted payloads of a recording (what N3 and N4 start
from). Read them next to the attack results (N3, N4, N6, N12): they describe the ciphertext, not what can be learnt
from it.

Per sample (busiest WIN_US x N_WIN run of the recording), master key m (index sample % keys) and m' = m with one
bit flipped (bit (37 * sample) % 128):
  key space            128 bits at every level (every subkey is derived from the master key)
  key sensitivity      encrypt under m and m': share of real CD words whose (x, y), polarity or ts[5:0] differ
                       (V1-V3), share of ciphertext bits that differ (V4); decrypt the m-packets with the subkeys
                       of m': share of CD events recovered exactly (event equality; with m itself: all, asserted),
                       and for V4 the share of packets whose AEAD tag verifies under m' (expected 0)
  NPCR / UACI          between the 8-bit count images of the m- and m'-ciphertexts (all events of the window)
  entropy              Shannon entropy (bits) of the event-address distribution, against log2(W H)
  adjacent correlation Pearson correlation of horizontally / vertically / diagonally adjacent count-image pixels
Mean and 95 % percentile bootstrap interval over samples. Writes sim_out/neuro/n18/standard_metrics.{json,md}.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import neuro_common as C  # noqa: E402
from model import ascon  # noqa: E402
from neuro import evt2, feistel, keys, levels  # noqa: E402
from neuro.packet import from_bytes  # noqa: E402
from neuro.sender import Config, Encryptor  # noqa: E402

WIN_US, N_WIN = 50_000, 4          # the busiest 200 ms of each recording
T_US = 1024
LEVELS = (1, 2, 3, 4)
TS_MASK = np.uint32(0x3F << 22)
XY_MASK = np.uint32(0x3FFFFF)
P_MASK = np.uint32(1 << 28)


def flip_bit(m, bit):
    b = bytearray(m)
    b[bit // 8] ^= 1 << (bit % 8)
    return bytes(b)


def seal(ev, geom, level, mkey):
    words = evt2.encode(ev, T_US)
    sk = keys.subkeys(mkey, C.CAM, C.BOOT, 0)
    sid = keys.session_id(C.CAM, C.BOOT, 0)
    enc = Encryptor(sk, sid, Config(level, 6 if level == 3 else 0, T_US, geom, None))
    return [from_bytes(r) for r in enc.push(words) + enc.flush()], sk, sid


def unseal_words(pkts, sk, sid, geom):
    """Payload words of V1-V3 packets after unprotect with subkeys sk (no tag check: the wrong-key view)."""
    out = []
    for p in pkts:
        h = p.header
        tb = feistel.make_tables(sk.perm, sid, h.packet_ctr, geom.W, geom.H) if h.level in levels.PERM_LEVELS else None
        out.append(levels.unprotect(p.payload, h.level, h.ts_bits, tb, sk.pol, sid, h.packet_ctr))
    return np.concatenate(out) if out else np.zeros(0, np.uint32)


def cd_words(words):
    w = np.asarray(words, dtype=np.uint32)
    return w[evt2.is_cd(w)]


def count_image(words, geom):
    ev, _ = evt2.decode(np.asarray(words, dtype=np.uint32))
    img = np.zeros((geom.H, geom.W), dtype=np.float64)
    np.add.at(img, (ev["y"].astype(np.int64), ev["x"].astype(np.int64)), 1.0)
    return img


def to8(img):
    m = img.max()
    return np.zeros_like(img, dtype=np.uint8) if m == 0 else np.rint(255.0 * img / m).astype(np.uint8)


def npcr_uaci(a8, b8):
    a, b = a8.astype(np.float64), b8.astype(np.float64)
    return float(np.mean(a != b)), float(np.mean(np.abs(a - b)) / 255.0)


def address_entropy(img):
    c = img[img > 0].ravel()
    if c.size == 0:
        return 0.0
    p = c / c.sum()
    return float(-(p * np.log2(p)).sum())


def adjacent_corr(img):
    pairs = {"h": (img[:, :-1], img[:, 1:]), "v": (img[:-1, :], img[1:, :]), "d": (img[:-1, :-1], img[1:, 1:])}
    out = {}
    for k, (a, b) in pairs.items():
        a, b = a.ravel(), b.ravel()
        out[k] = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else 0.0
    return out


def bit_diff(a, b):
    """Share of differing bits of two equal-length byte strings."""
    x = np.frombuffer(a, np.uint8) ^ np.frombuffer(b, np.uint8)
    return float(np.unpackbits(x).mean()) if len(x) else 0.0


def sample_metrics(ev, geom, i, nkeys):
    m = C.master(i % nkeys)
    m2 = flip_bit(m, (37 * i) % 128)
    plain_words = evt2.encode(ev, T_US)
    pimg = count_image(plain_words, geom)
    out = {"n_events": int(len(ev)), "plain": {"entropy": address_entropy(pimg), "corr": adjacent_corr(pimg)}}
    for lv in LEVELS:
        A, skA, sid = seal(ev, geom, lv, m)
        B, skB, _ = seal(ev, geom, lv, m2)
        assert [p.header.packet_ctr for p in A] == [p.header.packet_ctr for p in B], "packetisation depends on key"
        r = {}
        if lv == 4:
            r["ct_bit_change"] = bit_diff(b"".join(p.body for p in A), b"".join(p.body for p in B))
            ok = [ascon.decrypt(skB.aead, keys.nonce(sid, p.header.packet_ctr, 0), p.header.pack(), p.body + p.tag)
                  is not None for p in A]
            r["wrong_key_tag_ok"] = float(np.mean(ok)) if ok else 0.0
            out["V4"] = r
            continue
        wa = cd_words(np.concatenate([p.payload for p in A]))
        wb = cd_words(np.concatenate([p.payload for p in B]))
        assert len(wa) == len(wb), "event count depends on key"
        r["xy_change"] = float(np.mean((wa & XY_MASK) != (wb & XY_MASK)))
        r["p_change"] = float(np.mean((wa & P_MASK) != (wb & P_MASK)))
        r["ts_change"] = float(np.mean((wa & TS_MASK) != (wb & TS_MASK)))
        ref = cd_words(plain_words)
        right = cd_words(unseal_words(A, skA, sid, geom))
        assert np.array_equal(right, ref), f"V{lv}: decryption with the right key is not exact (sample {i})"
        wrong = cd_words(unseal_words(A, skB, sid, geom))
        r["wrong_key_exact"] = float(np.mean(wrong == ref))
        ia, ib = count_image(np.concatenate([p.payload for p in A]), geom), \
            count_image(np.concatenate([p.payload for p in B]), geom)
        r["npcr"], r["uaci"] = npcr_uaci(to8(ia), to8(ib))
        r["npcr_plain"], r["uaci_plain"] = npcr_uaci(to8(pimg), to8(ia))
        r["entropy"] = address_entropy(ia)
        r["corr"] = adjacent_corr(ia)
        out[f"V{lv}"] = r
    return out


def boot_ci(x, n=2000, seed=0):
    x = np.asarray(x, dtype=np.float64)
    if len(x) == 0:
        return [float("nan")] * 3
    if len(x) == 1:
        return [float(x[0])] * 3
    rng = np.random.default_rng(seed)
    bs = x[rng.integers(0, len(x), (n, len(x)))].mean(axis=1)
    return [float(x.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        else:
            out[key] = v
    return out


def summarise(per_sample):
    flat = [flatten(s) for s in per_sample]
    keys_ = sorted(set().union(*flat)) if flat else []
    return {k: boot_ci([f[k] for f in flat if k in f]) for k in keys_ if k != "n_events"}


def markdown(summ, geom):
    def g(k, d=3):
        v = summ.get(k)
        return "--" if v is None else f"{v[0]:.{d}f}"
    rows = []
    for lv in ("V1", "V2", "V3"):
        rows.append([lv, g(f"{lv}.xy_change"), g(f"{lv}.p_change"), g(f"{lv}.ts_change"), g(f"{lv}.wrong_key_exact", 4),
                     g(f"{lv}.npcr"), g(f"{lv}.uaci"), g(f"{lv}.entropy", 2), g(f"{lv}.corr.h"), g(f"{lv}.corr.v")])
    rows.append(["plain", "", "", "", "", "", "", g("plain.entropy", 2), g("plain.corr.h"), g("plain.corr.v")])
    md = [f"Key space: 128 bits at every level. log2(W H) = {np.log2(geom.W * geom.H):.2f} bits.", "",
          C.table(["level", "xy change", "p change", "ts change", "wrong-key exact", "NPCR", "UACI", "entropy",
                   "corr h", "corr v"], rows), "",
          f"V4: ciphertext bit change {g('V4.ct_bit_change')}, tags verifying under the wrong key "
          f"{g('V4.wrong_key_tag_ok')}."]
    return "\n".join(md)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    C.dataset_arg(ap)
    args = ap.parse_args(argv)
    limit = 3 if args.quick else (args.limit or 24)
    samples = C.load_samples(args.dataset, args.data, limit=limit, seed=args.seed)
    samples = C.crop_samples(samples, WIN_US, 1 if args.quick else N_WIN)
    per = []
    for i, (ev, _lab, _grp, geom, _fr) in enumerate(samples):
        per.append(sample_metrics(ev, geom, i, args.keys))
        print(f"sample {i + 1}/{len(samples)}: {len(ev)} events", flush=True)
    geom = samples[0][3]
    summ = summarise(per)
    data = {"results": summ, "per_sample": per, "key_bits": 128, "log2_WH": float(np.log2(geom.W * geom.H)),
            "geometry": [geom.W, geom.H], "dataset": args.dataset,
            "meta": C.meta(args, win_us=WIN_US, n_win=N_WIN, ci="percentile bootstrap over samples, 2000")}
    C.write("n18", "standard_metrics", data, markdown(summ, geom), args.out)
    return data


if __name__ == "__main__":
    main()
