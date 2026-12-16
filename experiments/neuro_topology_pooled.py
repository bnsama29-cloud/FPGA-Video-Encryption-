"""N4c: can an attacker who pools co-activation evidence over many packets learn the sensor layout?

Usage:
    python experiments/neuro_topology_pooled.py [--dataset eventreid --data <root>] [--T 1024] [--dt 20]
                                                [--train 200] [--test 50] [--quick]

Why (internal review R2, after N4b). N4b attacks one packet at a time. Inside one packet a fixed permutation is only a
relabelling, so any per-packet attack scores the same on V2 as on the plaintext (N4b: plain = V2 = ideal). The
attack that a fixed permutation would NOT survive pools evidence across packets: a seen address that always stands
for the same pixel builds up co-activation counts with the addresses of its true neighbours. V2 derives fresh tables
from the packet counter (DESIGN §4.3.2), so a seen address stands for a different pixel in every packet and pooled
counts should carry nothing. This script measures that directly, and shows what the per-packet refresh buys by
running the same attack on a 'static' variant that reuses the tables of packet 0 for every packet.

Method. Per recording, packets of T µs; the first --train packets are the attacker's training data, the next
--test packets are held out. Training: for every packet, link seen addresses that fire within dt µs (k = 8 most
recent, neuro.attacks.coactivation_graph) and add the links to one pooled count table over seen addresses.
The attacker's linker: each seen address -> the seen address it co-fired with most often (ties at random).
Held-out packet: for each active seen address whose learned partner is also active in that packet, the link is
right when the two true pixels are 4-neighbours. Per packet we report
  * precision: fraction of those links that are right,
  * chance: the same fraction for a partner drawn uniformly from the packet's other active addresses,
  * coverage: fraction of the packet's active addresses whose learned partner is active in it.
Views: plain (the attacker sees true addresses: the leak's upper bound), static (one Feistel table set for all
packets: what a design without per-packet tables would leak), V2 (the real scheme, fresh tables per packet) and
ideal (a fresh uniformly random injective relabelling per packet: the target). Packets with fewer than --min-addr
distinct addresses are skipped. Cluster bootstrap over recordings. Writes sim_out/neuro/n4c/pooled.{json,md}.
"""
import argparse

import numpy as np

import neuro_common as C
from neuro import attacks, feistel, keys
from neuro.stats import cluster_bootstrap_ci, n_clusters

SK = keys.subkeys(C.master(0), C.CAM, C.BOOT, 0)
SID = keys.session_id(C.CAM, C.BOOT, 0)
VIEWS = ("plain", "static", "V2", "ideal")
METRICS = ("precision", "chance", "coverage")


def packets(ev, T, n):
    """The first n non-empty packets of T µs of one recording (list of event arrays)."""
    k = (ev["t"].astype(np.int64) - int(ev["t"][0])) // T
    return [ev[k == kk] for kk in np.unique(k)[:n]]


def view(e, name, ctr, geom, rng, static_tables=None):
    """The addresses a keyless observer sees for packet ctr under one view (same event order as e)."""
    if name == "plain":
        return e
    out = e.copy()
    if name == "ideal":
        addr = e["y"].astype(np.int64) * geom.W + e["x"].astype(np.int64)
        uniq, inv = np.unique(addr, return_inverse=True)
        q = rng.choice(geom.W * geom.H, size=len(uniq), replace=False)[inv.reshape(-1)]
        out["x"], out["y"] = q % geom.W, q // geom.W
        return out
    t = static_tables if name == "static" else feistel.make_tables(SK.perm, SID, ctr, geom.W, geom.H)
    out["x"], out["y"] = feistel.permute(e["x"], e["y"], t)
    return out


def linear(xy, W):
    return xy[:, 1].astype(np.int64) * W + xy[:, 0].astype(np.int64)


def learn_partners(seen_packets, W, dt, rng):
    """{seen linear address: seen linear address it co-fired with most often} over all training packets."""
    pa, pb = [], []
    for s in seen_packets:
        uniq, r, c = attacks.coactivation_graph(s, dt_us=dt, k=8)
        if len(r) == 0:
            continue
        lin = linear(uniq, W)
        pa += [lin[r], lin[c]]
        pb += [lin[c], lin[r]]          # links are symmetric: count them for both ends
    if not pa:
        return {}
    a, b = np.concatenate(pa), np.concatenate(pb)
    pair, cnt = np.unique(np.stack([a, b], 1), axis=0, return_counts=True)
    # ties at random: sort by (node, -count, random key), keep the first row of every node
    o = np.lexsort((rng.random(len(cnt)), -cnt, pair[:, 0]))
    pair = pair[o]
    first = np.r_[True, pair[1:, 0] != pair[:-1, 0]]
    return dict(zip(pair[first, 0].tolist(), pair[first, 1].tolist()))


def score(true_ev, seen_ev, partner, W, min_addr):
    """(precision, chance, coverage) of the learned linker on one held-out packet, or None."""
    s_lin = linear(np.stack([seen_ev["x"], seen_ev["y"]], 1), W)
    t_xy = np.stack([true_ev["x"], true_ev["y"]], 1).astype(np.int64)
    uniq, idx = np.unique(s_lin, return_index=True)
    if len(uniq) < min_addr:
        return None
    pos = {int(a): (int(t_xy[i, 0]), int(t_xy[i, 1])) for a, i in zip(uniq, idx)}
    true_set = set(pos.values())
    hits, chance, covered = [], [], 0
    for a in uniq.tolist():
        b = partner.get(a)
        if b is None or b == a or b not in pos:
            continue
        covered += 1
        (xa, ya), (xb, yb) = pos[a], pos[b]
        hits.append(abs(xa - xb) + abs(ya - yb) == 1)
        nb = sum((xa + dx, ya + dy) in true_set for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        chance.append(nb / (len(uniq) - 1))
    if not hits:
        return None
    return float(np.mean(hits)), float(np.mean(chance)), covered / len(uniq)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.dataset_arg(ap)
    ap.add_argument("--T", type=int, nargs="+", default=[1024])
    ap.add_argument("--dt", type=int, nargs="+", default=[20])
    ap.add_argument("--train", type=int, default=200, help="training packets per recording")
    ap.add_argument("--test", type=int, default=50, help="held-out packets per recording")
    ap.add_argument("--min-addr", type=int, default=16)
    a = ap.parse_args()
    if a.quick:
        a.T, a.dt, a.train, a.test = [1024], [20], 20, 5
    samples = C.load_samples(a.dataset, a.data, limit=a.limit or (3 if a.quick else 40), seed=a.seed)
    rng = np.random.default_rng(a.seed)
    rows, res, skipped = [], [], []
    for T in a.T:
        for dt in a.dt:
            vals = {v: [] for v in VIEWS}
            groups = {v: [] for v in VIEWS}
            train_used = {v: [] for v in VIEWS}
            for ev, _, grp, geom, _ in samples:
                if len(ev) == 0:
                    continue
                pk = packets(ev, T, a.train + a.test)
                if len(pk) <= a.train:          # too short to hold out anything: use 80 % / 20 %
                    cut = int(0.8 * len(pk))
                else:
                    cut = a.train
                if cut < 1 or cut >= len(pk):
                    continue
                static = feistel.make_tables(SK.perm, SID, 0, geom.W, geom.H)
                for name in VIEWS:
                    seen = [view(e, name, ctr, geom, rng, static) for ctr, e in enumerate(pk)]
                    partner = learn_partners(seen[:cut], geom.W, dt, rng)
                    train_used[name].append(cut)
                    for e, s in zip(pk[cut:], seen[cut:]):
                        r = score(e, s, partner, geom.W, a.min_addr)
                        if r:
                            vals[name].append(r)
                            groups[name].append(grp)
            for name in VIEWS:
                if not vals[name]:
                    skipped.append(f"T {T} µs, dt {dt} µs, {name}: no held-out packet with at least {a.min_addr} "
                                   "distinct addresses and one covered address")
                    continue
                v = np.asarray(vals[name])
                ci = {m: cluster_bootstrap_ci(v[:, i], groups[name], n=500, seed=a.seed) for i, m in enumerate(METRICS)}
                tr = float(np.mean(train_used[name]))
                res.append({"T_us": T, "dt_us": dt, "view": name, "packets": len(v), "train_packets_mean": tr,
                            "clusters": n_clusters(groups[name]), **ci})
                rows.append((T, dt, name, round(tr), len(v), n_clusters(groups[name]), *(ci[m] for m in METRICS)))
    data = {"results": res, "skipped": skipped,
            "meta": C.meta(a, dataset=a.dataset, synthetic=a.data is None, n_keys=1,
                           ci="cluster bootstrap 95 % over recordings, 500 resamples")}
    md = ["# N4c pooled topology attack" + (" (synthetic smoke data)" if a.data is None else ""), "",
          "The attacker pools co-activation counts over the training packets of a recording and links every seen "
          "address to its most frequent partner; scored on held-out packets. precision: fraction of links whose "
          "true pixels are 4-neighbours; chance: the same for a uniformly drawn partner; coverage: fraction of "
          "active addresses whose learned partner is active. static = one table set for every packet (ablation); "
          "ideal = fresh random relabelling per packet.", "",
          C.table(["T µs", "dt µs", "view", "train packets", "test packets", "clusters", "precision", "chance",
                   "coverage"], rows)]
    if skipped:
        md += ["", "No row for: " + "; ".join(skipped) + "."]
    C.write("n4c", "pooled", data, "\n".join(md), a.out)


if __name__ == "__main__":
    main()
