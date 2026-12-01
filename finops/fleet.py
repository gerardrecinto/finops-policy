"""Cost per workload for a bare-metal fleet, provider comparison and hardware refresh break-even.

Rented servers cost their monthly rent. Owned servers cost capex spread over the
amortization months, plus colo space and power. Everything is per month in one currency.
"""

import csv
import sys

COLO_PER_SERVER = 120.0  # rack space, remote hands and cross-connects, per server per month
POWER_PER_KWH = 0.11
PUE = 1.4  # facility overhead on top of the server's own draw
HOURS = 730


def _num(row, key):
    value = (row.get(key) or "").strip()
    return float(value) if value else 0.0


def load(path):
    with open(path, newline="") as fh:
        return [dict(r) for r in csv.DictReader(fh)]


def monthly_cost(row, colo=COLO_PER_SERVER, kwh=POWER_PER_KWH, pue=PUE):
    """Monthly cost of one server row, with the parts shown so a number can be challenged."""
    if _num(row, "rent_month"):
        return {"rent": _num(row, "rent_month"), "capex": 0.0, "colo": 0.0, "power": 0.0, "total": _num(row, "rent_month")}
    months = _num(row, "amortize_months")
    if not months:
        raise ValueError(f"{row['server_id']}: set rent_month, or capex with amortize_months")
    capex = _num(row, "capex") / months
    power = _num(row, "watts") / 1000 * HOURS * pue * kwh
    return {"rent": 0.0, "capex": capex, "colo": colo, "power": power, "total": capex + colo + power}


def by_workload(rows, **rates):
    out = {}
    for r in rows:
        w = out.setdefault(r["workload"], {"servers": 0, "vcpu": 0.0, "nvme_tb": 0.0, "cost": 0.0})
        w["servers"] += 1
        w["vcpu"] += _num(r, "vcpu")
        w["nvme_tb"] += _num(r, "nvme_tb")
        w["cost"] += monthly_cost(r, **rates)["total"]
    for w in out.values():
        w["cost"] = round(w["cost"], 2)
        w["per_vcpu"] = round(w["cost"] / w["vcpu"], 2) if w["vcpu"] else 0.0
        w["per_tb"] = round(w["cost"] / w["nvme_tb"], 2) if w["nvme_tb"] else 0.0
    return out


def cheapest(offers, vcpu, ram_gb, nvme_tb, count=1):
    """Cheapest offer per provider that meets the need with `count` servers, cheapest first."""
    best = {}
    for o in offers:
        need = max(1, -(-vcpu // _num(o, "vcpu")), -(-ram_gb // _num(o, "ram_gb")), -(-nvme_tb // _num(o, "nvme_tb")))
        total = need * _num(o, "rent_month") * count
        if o["provider"] not in best or total < best[o["provider"]]["total"]:
            best[o["provider"]] = {"provider": o["provider"], "servers": int(need) * count, "total": round(total, 2)}
    return sorted(best.values(), key=lambda b: b["total"])


def refresh(old, new, **rates):
    """Should the owned server `new` replace `old`? Break-even in months on the new purchase price.

    Cost already spent on `old` is sunk, so only its forward cost counts: rent, or colo and power.
    One new server replaces vCPU ratio old servers, which ignores per-core speed. If the new box is
    faster per core, this understates the win.
    """
    o, n = monthly_cost(old, **rates), monthly_cost(new, **rates)
    replaces = _num(new, "vcpu") / _num(old, "vcpu")
    saving = replaces * (o["total"] - o["capex"]) - (n["total"] - n["capex"])
    spend = _num(new, "capex")
    return {
        "replaces": round(replaces, 2),
        "monthly_saving": round(saving, 2),
        "break_even_months": round(spend / saving, 1) if saving > 0 else None,
    }


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "cost":
        for name, w in sorted(by_workload(load(argv[1])).items()):
            print(f"{name:10} {w['servers']} servers  {w['cost']:>9.2f}/mo  {w['per_vcpu']:>6.2f}/vCPU  {w['per_tb']:>7.2f}/TB")
        return 0
    if len(argv) == 5 and argv[0] == "compare":
        for o in cheapest(load(argv[1]), *map(float, argv[2:5])):
            print(f"{o['provider']:10} {o['servers']} servers  {o['total']:>9.2f}/mo")
        return 0
    if len(argv) == 4 and argv[0] == "refresh":
        rows = {r["server_id"]: r for r in load(argv[1])}
        r = refresh(rows[argv[2]], rows[argv[3]])
        when = f"{r['break_even_months']} months" if r["break_even_months"] else "never"
        print(f"{argv[3]} replaces {r['replaces']} x {argv[2]}, saves {r['monthly_saving']}/mo, break-even {when}")
        return 0
    print("usage: python -m finops.fleet cost FLEET.csv | compare OFFERS.csv VCPU RAM_GB NVME_TB | refresh FLEET.csv OLD_ID NEW_ID")
    return 2


if __name__ == "__main__":
    sys.exit(main())
