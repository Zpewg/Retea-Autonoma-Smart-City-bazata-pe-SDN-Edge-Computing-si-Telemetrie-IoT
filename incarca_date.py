import glob
import os

import numpy as np
import pandas as pd

DATA = r"E:\RIP1\data"
OUT = r"E:\RIP1\dataset_windows.csv"
WINDOW_S = 20   # secunde de timp simulat (uptime router) per fereastra

# Doar legaturile dintre routere: restul contoarelor din PT sunt nefiabile
LINKS = {
    ("Router-A", "GigabitEthernet0/0/1"), ("Router-A", "GigabitEthernet0/0/2"),
    ("Router-A", "Serial0/1/0"),
    ("Router-B", "GigabitEthernet0/0/1"), ("Router-B", "GigabitEthernet0/0/2"),
    ("Router-C", "GigabitEthernet0/0/1"), ("Router-C", "GigabitEthernet0/0/2"),
    ("Router-D", "GigabitEthernet0/0/1"),
}


def load(kind):
    files = sorted(glob.glob(os.path.join(DATA, f"*_{kind}_*.csv")))
    if not files:
        raise SystemExit(f"Nu exista fisiere *_{kind}_*.csv in {DATA}")
    df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
    df = df.dropna(subset=["uptime_s"])
    df = df.drop_duplicates(subset=[c for c in df.columns if c != "collect_ms"])
    return df


def window_id(df):
    return (df["uptime_s"] // WINDOW_S).astype(int)


# ---------- timp: raport simulat / real (testeaza si Fast Forward) ----------
s = load("sum")
a0 = s[s["router"] == "Router-A"].sort_values(["run", "cycle"]).copy()
a0["ratio"] = a0.groupby("run")["uptime_s"].diff() / (a0.groupby("run")["real_ms"].diff() / 1000)
print("Raport timp simulat / timp real: mediana =", round(a0["ratio"].median(), 2),
      "| maxim =", round(a0["ratio"].max(), 2))

s["win"] = window_id(s)
lab = s.groupby(["run", "win"])["label"].agg(
    lambda x: x.iloc[0] if x.nunique() == 1 else "mixed").rename("label")
ospf = s.groupby(["run", "win", "router"])["ospf_full"].min().unstack("router")
ospf.columns = [f"{r}|ospf_full_min" for r in ospf.columns]

# ---------- interfete: diferente intre cicluri -> rate ----------
ifs = load("if")
mask = [(r, i) in LINKS for r, i in zip(ifs["router"], ifs["iface"])]
ifs = ifs[mask].sort_values(["run", "router", "iface", "uptime_s", "cycle"]).copy()
CNT = ["in_pkts", "in_bytes", "out_pkts", "out_bytes", "in_err", "out_err", "in_drops", "out_drops"]
g = ifs.groupby(["run", "router", "iface"])
for c in CNT:
    ifs["d_" + c] = g[c].diff()
ifs["dt"] = g["uptime_s"].diff()
for c in CNT:
    ifs.loc[ifs["d_" + c] < 0, "d_" + c] = np.nan   # contor resetat
ifs = ifs[ifs["dt"] > 0].copy()
ifs["win"] = window_id(ifs)
ifs["iface"] = ifs["iface"].str.replace("GigabitEthernet", "Gi").str.replace("Serial", "Se")
agg = ifs.groupby(["run", "win", "router", "iface"]).agg(
    dt=("dt", "sum"),
    in_pkts=("d_in_pkts", "sum"), out_pkts=("d_out_pkts", "sum"),
    in_bytes=("d_in_bytes", "sum"), out_bytes=("d_out_bytes", "sum"),
    errs=("d_in_err", "sum"), drops=("d_out_drops", "sum"),
).reset_index()
agg = agg[agg["dt"] >= WINDOW_S * 0.5]               # ferestre acoperite macar pe jumatate
metrics = ["in_pkts", "out_pkts", "in_bytes", "out_bytes", "errs", "drops"]
for m in metrics:
    agg[m + "_ps"] = agg[m] / agg["dt"]
wide = agg.pivot_table(index=["run", "win"], columns=["router", "iface"],
                       values=[m + "_ps" for m in metrics])
wide.columns = [f"{r}|{i}|{m}" for m, r, i in wide.columns]

# ---------- ACL: potriviri pe regula, rata ----------
acl = load("acl").sort_values(["run", "router", "acl", "seq", "uptime_s", "cycle"]).copy()
ga = acl.groupby(["run", "router", "acl", "seq"])
acl["d"] = ga["matches"].diff()
acl["dt"] = ga["uptime_s"].diff()
acl.loc[acl["d"] < 0, "d"] = np.nan
acl = acl[acl["dt"] > 0].copy()
acl["win"] = window_id(acl)
r = acl.groupby(["run", "win", "router", "acl", "seq"]).agg(
    d=("d", "sum"), dt=("dt", "sum")).reset_index()
r["rate"] = r["d"] / r["dt"]
r = r[r["dt"] >= WINDOW_S * 0.5]
awide = r.pivot_table(index=["run", "win"], columns=["router", "acl", "seq"], values="rate")
awide.columns = [f"{rt}|ACL{n}.{sq}|hits_ps" for rt, n, sq in awide.columns]

# ---------- set final ----------
ds = pd.concat([lab, wide, awide, ospf], axis=1).reset_index()
ds = ds[~ds["label"].isin(["mixed", "test", "ff_test", "unlabeled"])]
ds = ds.dropna(subset=list(wide.columns) + list(awide.columns))
ds.to_csv(OUT, index=False)

feat = [c for c in ds.columns if c not in ("run", "win", "label")]
const = [c for c in feat if ds[c].nunique(dropna=True) <= 1]
print(f"\nFerestre: {len(ds)} (cate {WINDOW_S} s simulat) | coloane: {len(feat)}")
print(ds["label"].value_counts().to_string())
print("\nColoane constante (fara informatie):", const)
print("\nColoane cu cele mai multe NaN:")
print(ds[feat].isna().mean().sort_values(ascending=False).head(6).round(2).to_string())
print("\nMedia si maximul coloanelor care variaza:")
print(ds[[c for c in feat if c not in const]].agg(["mean", "max"]).T.round(2).to_string())
print(f"\nScris: {OUT}")