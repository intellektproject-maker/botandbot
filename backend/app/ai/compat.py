"""Rule-based electrical checks over verified catalogue data. Missing data always reads as "not verified", never as a pass."""
from typing import Any

from ..models import Product

# electrical keys: role, logic_v, logic_tolerant_v, supply_min_v, supply_max_v, current_ma, stall_ma,
#                  drive_min_v, drive_max_v, drive_ma, out_v, out_ma, needs


def check(products: list[Product]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(level: str, title: str, detail: str, *parts: Product) -> None:
        out.append({"level": level, "title": title, "detail": detail, "sources": [{"name": p.name, "slug": p.slug} for p in parts]})

    by: dict[str, list[Product]] = {}
    for p in products:
        by.setdefault((p.electrical or {}).get("role", "unknown"), []).append(p)
    controllers, drivers, motors = by.get("controller", []), by.get("motor_driver", []), by.get("motor", [])
    supplies = by.get("battery", []) + by.get("supply", [])

    if motors and not drivers:
        for m in motors:
            add("warn", "Motor driver missing", f"{m.name} draws more current than a controller pin can supply, so add a motor driver.", m)
    for m in motors:
        me = m.electrical
        for d in drivers:
            de = d.electrical
            need = ("drive_min_v", "drive_max_v", "drive_ma")
            if not all(k in de for k in need) or "supply_max_v" not in me:
                add("unknown", "Driver match not verified", f"The catalogue has no full ratings for {d.name} with {m.name}. Check both datasheets.", d, m)
                continue
            if not (de["drive_min_v"] <= me["supply_max_v"] and de["drive_max_v"] >= me.get("supply_min_v", 0)):
                add("fail", "Motor voltage outside driver range", f"{d.name} drives {de['drive_min_v']} to {de['drive_max_v']} V, but {m.name} runs at up to {me['supply_max_v']} V.", d, m)
            elif "stall_ma" not in me:
                add("unknown", "Stall current not verified", f"The catalogue has no stall current for {m.name}. {d.name} is rated for {de['drive_ma']} mA per channel.", d, m)
            elif me["stall_ma"] > de["drive_ma"]:
                add("warn", "Stall current above driver rating", f"{m.name} can draw {me['stall_ma']} mA when stalled, above the {de['drive_ma']} mA per channel of {d.name}.", d, m)
            else:
                add("ok", "Motor and driver match", f"{d.name} covers the voltage and the {me['stall_ma']} mA stall current of {m.name}.", d, m)
    for c in controllers:
        logic = c.electrical.get("logic_v")
        for p in products:
            e = p.electrical or {}
            if p is c or e.get("role") not in ("sensor", "module", "display", "motor_driver", "servo"):
                continue
            theirs = e.get("logic_v")
            if theirs is None or logic is None:
                add("unknown", "Logic level not verified", f"The catalogue does not list signal levels for {p.name}. Check its datasheet with {c.name}.", p, c)
            elif theirs > logic and theirs > c.electrical.get("logic_tolerant_v", logic) and e.get("drives_pin", True):
                add("warn", "Level shifting needed", f"{p.name} signals at {theirs} V, and {c.name} pins are rated for {logic} V. Add a level shifter or a resistor divider.", p, c)
            elif theirs < logic and not e.get("accepts_5v", False) and logic > 3.6:
                add("warn", "Level shifting needed", f"{c.name} drives {logic} V, and {p.name} expects {theirs} V signals. Add a level shifter.", p, c)
            else:
                add("ok", "Signal levels match", f"{p.name} works with the {logic} V pins of {c.name}.", p, c)
    volts = [(s, s.electrical.get("out_v")) for s in supplies]
    for s, v in volts:
        if v is None:
            add("unknown", "Supply voltage not verified", f"The catalogue has no output voltage for {s.name}.", s)
            continue
        for d in drivers:
            lo, hi = d.electrical.get("drive_min_v"), d.electrical.get("drive_max_v")
            if lo is not None and hi is not None:
                good = lo <= v <= hi
                add("ok" if good else "fail", "Supply and driver " + ("match" if good else "do not match"),
                    f"{s.name} gives {v} V, and {d.name} accepts {lo} to {hi} V.", s, d)
    if controllers and motors and not supplies:
        add("warn", "Power source missing", "Motors should not run from the controller's USB supply. Add a battery or power supply.", *motors[:1])
    load = sum(int((p.electrical or {}).get("current_ma", 0)) for p in products if (p.electrical or {}).get("role") not in ("battery", "supply"))
    for s in supplies:
        cap = s.electrical.get("out_ma")
        if cap and load > cap:
            add("warn", "Supply may be too small", f"Listed parts draw about {load} mA together, above the {cap} mA of {s.name}.", s)
    order = {"fail": 0, "warn": 1, "unknown": 2, "ok": 3}
    return sorted(out, key=lambda x: order[x["level"]])
