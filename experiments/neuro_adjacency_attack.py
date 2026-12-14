"""N4b: does co-activation of neighbouring pixels reveal the V2/V3 layout of a packet without the key?

Usage:
    python experiments/neuro_adjacency_attack.py [--dataset dvsgesture --data <root>] [--T 256 1024 4096]
                                                 [--dt 5 20 64] [--quick]

Method (DESIGN §4.3.6 item 3, §8.2 N4b). For every packet of a V2 stream the attacker sees the permuted addresses
and their timestamps (keyless extraction). It links addresses that fire within dt µs (k = 8 most recent), embeds
the graph in 2-D by a Laplacian eigenmap (neuro.attacks.adjacency_embed), aligns the embedding to the true pixel
positions (the experimenter knows them: the permutation is word-local, so the i-th CD word of the payload is the
i-th event of the packet) and reports
  * recovered 4-neighbour fraction (true 4-neighbour pairs that are 4-nearest neighbours in the embedding),
  * normalised Procrustes error (0 = layout recovered up to similarity, 1 = nothing),
  * top-partner precision: a stronger linker without any embedding; each address is linked to the address it
    co-fires with most often (ties broken at random), and the score is the fraction of those links that are true 4-neighbours,
    next to its chance level (the same fraction for a uniformly drawn partner),
per T and dt, against these references: plaintext addresses (the leak's upper bound: the embedding of the true
layout), the ideal permutation control (Knuth shuffle, §4.4, sensors up to 20 000 pixels), the ideal relabelling
(a fresh uniformly random injective map of the packet's active addresses, any sensor size; within one packet it
gives the attacker the same view as a uniform permutation of the whole sensor) and a random embedding (the chance
level of neighbour recovery and Procrustes error). A leak that also appears under shuffle/ideal belongs to V2 in
principle, not to the Feistel. Each row also reports neighbour availability: the fraction of active pixels with at
least one 4-neighbour active in the same packet, a ceiling for any attack inside one packet (tables are fresh per
packet, so evidence cannot be pooled across packets). Packets with fewer than --min-addr distinct addresses are
skipped. Cluster bootstrap over recordings (groups).
Writes sim_out/neuro/n4b/adjacency.{json,md}.
"""
import argparse

import numpy as np

import neuro_common as C
from neuro import attacks, evt2, feistel, keys
from neuro.stats import cluster_bootstrap_ci, n_clusters

SK = keys.subkeys(C.master(0), C.CAM, C.BOOT, 0)
SID = keys.session_id(C.CAM, C.BOOT, 0)


def packet_views(ev, geom, T, max_packets, rng=None):
    """[(true events, V2 events, shuffled events or None, ideal-relabelled events)] per packet, same event order."""
    rng = rng if rng is not None else np.random.default_rng(0)
    out = []
    k = (ev["t"].astype(np.int64) - int(ev["t"][0])) // T
    for ctr, kk in enumerate(np.unique(k)[:max_packets]):
        e = ev[k == kk]
        t = feistel.make_tables(SK.perm, SID, ctr, geom.W, geom.H)
        px, py = feistel.permute(e["x"], e["y"], t)
        v2 = e.copy()
        v2["x"], v2["y"] = px, py
        perm = feistel.shuffle_table(SK.perm, SID, ctr, geom.W, geom.H) if geom.W * geom.H <= 20000 else None
        sh = None
        if perm is not None:
            sh = e.copy()
            q = perm[e["y"].astype(np.int64) * geom.W + e["x"]]
            sh["x"], sh["y"] = q % geom.W, q // geom.W
        out.append((e, v2, sh, ideal_relabel(e, geom, rng)))
    return out


def ideal_relabel(e, geom, rng):
    """Map the packet's distinct addresses to distinct addresses drawn uniformly from the sensor (fresh per call)."""
    addr = e["y"].astype(np.int64) * geom.W + e["x"].astype(np.int64)
    uniq, inv = np.unique(addr, return_inverse=True)
    q = rng.choice(geom.W * geom.H, size=len(uniq), replace=False)[inv.reshape(-1)]
    out = e.copy()
    out["x"], out["y"] = q % geom.W, q // geom.W
    return out


METRICS = ("neighbour_recovery", "procrustes", "top_partner", "top_partner_chance", "availability")


def score(true_ev, seen_ev, dt, min_addr, rng=None):
    """(neighbour recovery, procrustes error, top-partner precision, its chance, availability) of seen vs true.

    With rng given, the embedding is replaced by random Gaussian points (the chance row)."""
    addr, r, c = attacks.coactivation_graph(seen_ev, dt_us=dt, k=8)
    if len(addr) < min_addr:
        return None
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(seen_ev["x"], seen_ev["y"]))}
    idx = [key[(int(a), int(b))] for a, b in addr]
    true_xy = np.stack([true_ev["x"][idx], true_ev["y"][idx]], 1)
    if rng is None:
        _, emb = attacks.adjacency_embed(seen_ev, dt_us=dt, k=8)
    else:
        emb = rng.standard_normal((len(addr), 2))
    tp, tpc = attacks.top_partner_precision(true_xy, len(addr), r, c, rng=np.random.default_rng(len(addr)))
    return (attacks.neighbour_recovery(true_xy, emb), attacks.procrustes_error(true_xy, emb), tp, tpc,
            attacks.neighbour_availability(true_xy))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.dataset_arg(ap)
    ap.add_argument("--T", type=int, nargs="+", default=[256, 1024, 4096])
    ap.add_argument("--dt", type=int, nargs="+", default=[5, 20, 64])
    ap.add_argument("--packets", type=int, default=20, help="packets per sample")
    ap.add_argument("--min-addr", type=int, default=16)
    a = ap.parse_args()
    if a.quick:
        a.T, a.dt, a.packets = [1024], [20], 3
    samples = C.load_samples(a.dataset, a.data, limit=a.limit or (3 if a.quick else 40), seed=a.seed)
    rows, res, skipped = [], [], []
    views = ("plain", "V2", "shuffle", "ideal", "random")
    rng = np.random.default_rng(a.seed)
    for T in a.T:
        for dt in a.dt:
            vals = {v: [] for v in views}
            groups = {v: [] for v in views}
            no_shuffle = False
            for ev, _, grp, geom, _ in samples:
                if len(ev) == 0:
                    continue
                for e, v2, sh, ideal in packet_views(ev, geom, T, a.packets, rng):
                    no_shuffle |= sh is None
                    for name, seen, r in (("plain", e, None), ("V2", v2, None), ("shuffle", sh, None),
                                          ("ideal", ideal, None), ("random", e, rng)):
                        if seen is None:
                            continue
                        s = score(e, seen, dt, a.min_addr, r)
                        if s:
                            vals[name].append(s)
                            groups[name].append(grp)
            for name in views:
                if not vals[name]:
                    why = ("sensor above 20 000 pixels: the Knuth shuffle table is not built, see 'ideal'"
                           if name == "shuffle" and no_shuffle else
                           f"no packet with at least {a.min_addr} distinct addresses (--min-addr)")
                    skipped.append(f"T {T} µs, dt {dt} µs, {name}: {why}")
                    continue
                v = np.asarray(vals[name])
                ci = {m: cluster_bootstrap_ci(v[:, i], groups[name], n=500, seed=a.seed) for i, m in enumerate(METRICS)}
                res.append({"T_us": T, "dt_us": dt, "view": name, "packets": len(v),
                            "clusters": n_clusters(groups[name]), **ci})
                rows.append((T, dt, name, len(v), n_clusters(groups[name]), *(ci[m] for m in METRICS)))
    data = {"results": res, "skipped": skipped,
            "meta": C.meta(a, dataset=a.dataset, synthetic=a.data is None, n_keys=1,
                           ci="cluster bootstrap 95 % over recordings, 500 resamples")}
    md = ["# N4b adjacency attack" + (" (synthetic smoke data)" if a.data is None else ""), "",
          "neighbour recovery: fraction of true 4-neighbour pairs found; Procrustes: 0 = layout recovered; "
          "top partner: fraction of strongest co-activation links that are true 4-neighbours (chance next to it); "
          "availability: fraction of active pixels with an active 4-neighbour in the same packet (ceiling). "
          "'random' = random embedding (chance level of the first two columns).", "",
          C.table(["T µs", "dt µs", "view", "packets", "clusters", "neighbour recovery", "Procrustes error",
                   "top partner", "top partner chance", "availability"], rows)]
    if skipped:     # e.g. N-MNIST (34 x 34, ~13 events per 1 ms packet): no packet reaches --min-addr addresses
        md += ["", "No row for: " + "; ".join(skipped) + "."]
    C.write("n4b", "adjacency", data, "\n".join(md), a.out)


if __name__ == "__main__":
    main()
