import csv
import io
import json
import math
import random
import statistics
from collections import defaultdict
from datetime import datetime

# =====================================================================
# 1. CONFIGURATION (preserved from epitwin_visual.py)
# =====================================================================
W, H = 1340, 780
CENTER = (700, 400)
CX, CY = CENTER

DAY_TICKS = 480
MAX_DAYS = 90
WALK_SPEED = 2.4
CONTACT_R = 14.0
CELL = 16
VAX_EFFICACY = 0.85
QUAR_DAYS = 10
TRACE_DAYS = 14
TRACE_RATE = 0.65
DETECT_DELAY = (1.0, 6.0)
AWARENESS_FACTOR = 0.60
PHASE_EDGES = [0.08, 0.40, 0.58, 0.85, 0.93]
PHASE_NAMES = ["Arrival", "Class AM", "Lunch", "Class PM", "Evening", "Night"]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

BETA_LEVELS = [
    ("Low", 0.0002),
    ("Moderate", 0.0005),
    ("High", 0.0010),
    ("Surge", 0.0020),
]

ZONE_RISK = {
    "DORM": 1.4,
    "CANTEEN": 1.2,
    "LIB": 1.0,
    "OVAL": 0.6,
    "GATE": 0.8,
    "CLINIC": 0.0,
}
LIMIT_FRAC = {"CANTEEN": 0.10, "LIB": 0.08, "OVAL": 0.12}

COLLEGES = [
    ("CIC", "College of Information and Computing", "#3498db", "Information & Computing"),
    ("CoE", "College of Engineering", "#e67e22", "Engineering"),
    ("CAS", "College of Arts and Sciences", "#2eb872", "Arts & Sciences"),
    ("CEd", "College of Education", "#9b59b6", "Education"),
    ("CBA", "College of Business Administration", "#e6be14", "Business Admin."),
    ("CT", "College of Technology", "#d65046", "Technology"),
    ("CAEc", "College of Applied Economics", "#1aa896", "Applied Economics"),
]
COLLEGE_CODES = [c[0] for c in COLLEGES]
COLLEGE_INFO = {c[0]: c for c in COLLEGES}

STATE_COLORS = {
    "S": "#2e86de",
    "E": "#f39c12",
    "I": "#e74c3c",
    "R": "#27ae60",
    "V": "#8e44ad",
}
STATE_NAMES = {
    "S": "Susceptible",
    "E": "Exposed",
    "I": "Infectious (rash)",
    "R": "Recovered",
    "V": "Vaccinated",
}

SCENARIOS = [
    dict(name="S1 Baseline (no intervention)", beta_idx=1, rules=[], iso=0.8, vax=0.0),
    dict(name="S2 Isolation + Contact Tracing", beta_idx=1, rules=["isolation", "tracing"], iso=0.8, vax=0.0),
    dict(
        name="S3 Full Response",
        beta_idx=1,
        rules=["isolation", "tracing", "vax", "awareness", "limits"],
        iso=0.8,
        vax=0.10,
    ),
    dict(name="S4 High Transmission (no intervention)", beta_idx=2, rules=[], iso=0.8, vax=0.0),
    dict(name="S5 40% Pre-vaccinated", beta_idx=1, rules=[], iso=0.8, vax=0.40),
]
RULE_KEYS = ["isolation", "tracing", "limits", "vax", "awareness"]
RULE_LABELS = {
    "isolation": "Clinic Isolation",
    "tracing": "Contact Tracing",
    "limits": "Gathering Limits",
    "vax": "Ring Vaccination",
    "awareness": "Awareness Campaign",
}

EVENT_FIELDS = [
    "event_id", "simulation_id", "tick", "day", "weekday", "clock",
    "event_type", "person_id", "college", "new_state", "location",
]


def build_zone_rects():
    rects = {}
    n = len(COLLEGES)
    for i, (code, name, col, short) in enumerate(COLLEGES):
        a = math.radians(-90 + i * 360 / n)
        cx, cy = CX + 400 * math.cos(a), CY + 255 * math.sin(a)
        rects[code] = {
            "key": code,
            "label": code,
            "name": name,
            "short": short,
            "x": int(cx - 70),
            "y": int(cy - 44),
            "w": 140,
            "h": 88,
            "kind": "college",
            "color": col,
        }
    rects["LIB"] = {
        "key": "LIB", "label": "LIBRARY", "name": "University Library", "short": "Library",
        "x": 635, "y": 217, "w": 130, "h": 56, "kind": "library", "color": "#7864a0",
    }
    rects["CANTEEN"] = {
        "key": "CANTEEN", "label": "CANTEEN", "name": "Campus Canteen", "short": "Canteen",
        "x": 635, "y": 520, "w": 130, "h": 56, "kind": "canteen", "color": "#d68c3c",
    }
    rects["CLINIC"] = {
        "key": "CLINIC", "label": "CLINIC", "name": "University Clinic / Isolation Ward", "short": "Clinic",
        "x": 386, "y": 320, "w": 76, "h": 100, "kind": "clinic", "color": "#c83232",
    }
    rects["DORM"] = {
        "key": "DORM", "label": "DORM", "name": "Campus Dormitory", "short": "Dormitory",
        "x": 938, "y": 315, "w": 80, "h": 100, "kind": "dorm", "color": "#8c4650",
    }
    rects["OVAL"] = {
        "key": "OVAL", "label": "BIG OVAL", "name": "USeP Big Oval", "short": "Big Oval",
        "x": CX - 200, "y": CY - 90, "w": 400, "h": 180, "kind": "oval", "color": "#4b8b52",
    }
    rects["GATE"] = {
        "key": "GATE", "label": "MAIN GATE", "name": "USeP Obrero Main Gate", "short": "Main Gate",
        "x": 18, "y": 372, "w": 76, "h": 62, "kind": "gate", "color": "#94a3b8",
    }
    return rects


ZONE_RECTS = build_zone_rects()
BUILDING_KEYS = [k for k, v in ZONE_RECTS.items() if v["kind"] not in ("oval", "gate")]


def random_point(rng, zone):
    if zone == "OVAL":
        a = rng.uniform(0, 2 * math.pi)
        r = math.sqrt(rng.uniform(0.05, 1.0))
        return CX + 200 * r * math.cos(a), CY + 90 * r * math.sin(a)
    if zone in ("GATE", "OFF"):
        return rng.uniform(48, 92), rng.uniform(378, 422)
    z = ZONE_RECTS[zone]
    return rng.uniform(z["x"] + 14, z["x"] + z["w"] - 14), rng.uniform(z["y"] + 14, z["y"] + z["h"] - 12)


class Person:
    __slots__ = (
        "id", "college", "year", "dorm", "state", "timer", "x", "y", "tx", "ty",
        "zone", "away", "leaving", "isolating", "quar", "present", "force",
        "contacts", "secondary", "infected_by", "infected_day", "onset_day",
        "detected", "detect_timer", "compliant", "phase_seen", "pending", "delay", "speed",
    )

    def __init__(self, pid, sim):
        r = sim.rng
        self.id = pid
        self.college = r.choice(COLLEGE_CODES)
        self.year = r.randint(1, 4)
        self.dorm = r.random() < 0.30
        self.state, self.timer = "S", 0.0
        self.x, self.y = random_point(r, "OFF")
        self.tx, self.ty = self.x, self.y
        self.zone = "OFF"
        self.away, self.leaving, self.isolating = True, False, False
        self.quar, self.present, self.force = 0.0, False, False
        self.contacts, self.secondary = {}, 0
        self.infected_by = self.infected_day = self.onset_day = None
        self.detected, self.detect_timer, self.compliant = False, 0.0, False
        self.phase_seen, self.pending, self.delay = -1, False, 0.0
        self.speed = r.uniform(0.85, 1.2) * WALK_SPEED

    def set_zone(self, sim, z):
        sim.zcount[self.zone] -= 1
        self.zone = z
        sim.zcount[z] += 1

    def go_to(self, sim, z):
        self.set_zone(sim, z)
        self.tx, self.ty = random_point(sim.rng, z)

    def start_leaving(self, sim):
        if self.away:
            return
        self.leaving = True
        self.go_to(sim, "GATE")

    def onset(self, sim):
        P = sim.params
        self.state = "I"
        dur = max(7.0, min(21.0, sim.rng.gauss(P["infectious_days"], 3.0)))
        self.timer = dur * DAY_TICKS
        self.onset_day = sim.day
        self.detect_timer = sim.rng.uniform(*DETECT_DELAY) * DAY_TICKS
        self.compliant = sim.rng.random() < P["iso_compliance"]
        sim.log("Progression", self.id, "Infectious", self.zone)
        sim.say(f"#{self.id} ({self.college}) developed rash - infectious")
        if self.quar > 0:
            self.detected = True
            if sim.rules["isolation"] and self.compliant:
                self.go_isolate(sim)

    def recover(self, sim):
        self.state = "R"
        self.isolating = False
        sim.secondary_done.append(self.secondary)
        self.present = True
        self.pending, self.delay = True, sim.rng.randint(0, 40)
        sim.log("Progression", self.id, "Recovered", self.zone)
        sim.say(f"#{self.id} ({self.college}) recovered")

    def go_isolate(self, sim):
        self.isolating, self.quar, self.leaving = True, 0.0, False
        if self.away:
            self.away = False
            self.x, self.y = random_point(sim.rng, "GATE")
        self.go_to(sim, "CLINIC")
        sim.log("Intervention", self.id, "Clinic_Isolation", "CLINIC")
        sim.say(f"#{self.id} ({self.college}) isolated at Clinic")

    def pick_dest(self, sim):
        r, ph, wk, home = sim.rng, sim.phase, sim.weekend, self.college
        if wk:
            if ph == 5:
                return "DORM" if self.dorm else "LEAVE"
            opts = (
                [("DORM", 0.4), ("OVAL", 0.25), ("LIB", 0.2), ("CANTEEN", 0.15)]
                if self.dorm
                else [("OVAL", 0.4), ("LIB", 0.3), ("CANTEEN", 0.3)]
            )
            fallback = "DORM" if self.dorm else "LEAVE"
        else:
            fallback = home
            if ph in (0, 1):
                return home
            if ph == 2:
                opts = [("CANTEEN", 0.5), ("OVAL", 0.2), ("LIB", 0.12), (home, 0.18)]
            elif ph == 3:
                other = r.choice([c for c in COLLEGE_CODES if c != home])
                opts = [(home, 0.68), ("LIB", 0.15), (other, 0.12), ("OVAL", 0.05)]
            elif ph == 4:
                opts = (
                    [("DORM", 0.55), ("OVAL", 0.30), ("CANTEEN", 0.15)]
                    if self.dorm
                    else [("OVAL", 0.45), ("CANTEEN", 0.20), ("LEAVE", 0.35)]
                )
            else:
                return "DORM" if self.dorm else "LEAVE"
        if sim.rules["limits"]:
            opts = [(z, w) for z, w in opts if not sim.is_full(z)] or [(fallback, 1)]
        zs, ws = zip(*opts)
        return r.choices(zs, ws)[0]

    def replan(self, sim):
        r = sim.rng
        if self.isolating:
            self.go_to(sim, "CLINIC")
            return
        if self.quar > 0:
            self.start_leaving(sim)
            return
        if sim.phase == 0:
            att = (0.70 if self.dorm else 0.12) if sim.weekend else (0.96 if self.dorm else 0.90)
            self.present = r.random() < att or (self.force and sim.day == 1)
        if not self.present:
            self.start_leaving(sim)
            return
        dest = self.pick_dest(sim)
        if dest == "LEAVE":
            self.start_leaving(sim)
            return
        if self.away:
            self.away = False
            self.x, self.y = random_point(r, "DORM" if self.dorm else "GATE")
        self.leaving = False
        self.go_to(sim, dest)

    def update(self, sim, dt):
        st = self.state
        if st == "E":
            self.timer -= dt
            if self.timer <= 0:
                self.onset(sim)
        elif st == "I":
            self.timer -= dt
            if self.timer <= 0:
                self.recover(sim)
            elif not self.detected:
                self.detect_timer -= dt
                if self.detect_timer <= 0 and (
                    sim.rules["isolation"] or sim.rules["tracing"] or sim.rules["vax"]
                ):
                    sim.report_case(self)
        if self.quar > 0:
            self.quar = max(0.0, self.quar - dt)

        if self.phase_seen != sim.phase:
            self.phase_seen = sim.phase
            self.pending, self.delay = True, sim.rng.randint(0, 70)
        if self.pending:
            self.delay -= dt
            if self.delay <= 0:
                self.pending = False
                self.replan(sim)

        if self.away:
            return
        dx, dy = self.tx - self.x, self.ty - self.y
        d2 = dx * dx + dy * dy
        if d2 > 16:
            d = math.sqrt(d2)
            step = min(d, self.speed * dt)
            self.x += dx / d * step
            self.y += dy / d * step
        elif self.leaving:
            self.leaving, self.away = False, True
            self.set_zone(sim, "OFF")
        elif sim.rng.random() < 0.006 * dt:
            self.tx, self.ty = random_point(sim.rng, self.zone)


def make_params(cfg):
    return dict(
        population=cfg["population"],
        init_infected=min(cfg["init_infected"], cfg["population"]),
        beta=BETA_LEVELS[cfg["beta_idx"]][1],
        beta_label=BETA_LEVELS[cfg["beta_idx"]][0],
        iso_compliance=cfg["iso_compliance"],
        vax_cov=cfg["vax_cov"],
        incubation_days=7.0,
        infectious_days=14.0,
    )


class Simulation:
    def __init__(self, params, rules=None, seed=None, verbose=True):
        self.params = dict(params)
        self.rules = {k: False for k in RULE_KEYS}
        if rules:
            self.rules.update(rules)
        self.seed = seed if seed is not None else random.randrange(1_000_000)
        self.rng = random.Random(self.seed)
        self.verbose = verbose
        self.sim_id = f"EPITWIN_{datetime.now().strftime('%H%M%S')}_{self.seed}"
        self.tick, self.day, self.frac, self.phase, self.weekend = 0, 1, 0.0, 0, False
        self.events, self.feed = [], []
        self.zcount = defaultdict(int)
        self.secondary_done, self.history = [], []
        self.quar_total = self.vax_total = 0
        self.finished = False
        self.peak_i, self.peak_day = 0, 0

        n = self.params["population"]
        self.people = [Person(i, self) for i in range(n)]
        self.zcount["OFF"] = n
        seeds = self.rng.sample(range(n), min(self.params["init_infected"], n))
        for i in seeds:
            p = self.people[i]
            p.state, p.force = "I", True
            p.timer = self.rng.uniform(0.3, 1.0) * self.params["infectious_days"] * DAY_TICKS
            p.detect_timer = self.rng.uniform(*DETECT_DELAY) * DAY_TICKS
            p.compliant = self.rng.random() < self.params["iso_compliance"]
        sset = set(seeds)
        for p in self.people:
            if p.id not in sset and self.rng.random() < self.params["vax_cov"]:
                p.state = "V"
        self.cum_cases = len(seeds)
        self.prev_cum = self.cum_cases
        self.record_day()
        self.say(f"Outbreak seeded: {len(seeds)} index case(s)")

    def log(self, kind, pid, new_state, loc):
        if self.verbose:
            college = self.people[pid].college if 0 <= pid < len(self.people) else "CAMPUS"
            self.events.append(
                {
                    "event_id": len(self.events) + 1,
                    "simulation_id": self.sim_id,
                    "tick": self.tick,
                    "day": self.day,
                    "weekday": self.weekday_name,
                    "clock": self.clock_str,
                    "event_type": kind,
                    "person_id": pid,
                    "college": college,
                    "new_state": new_state,
                    "location": loc,
                }
            )

    def say(self, text):
        if self.verbose:
            self.feed.append(f"D{self.day:<2} {text}")
            self.feed = self.feed[-12:]

    @property
    def weekday_name(self):
        return WEEKDAYS[(self.day - 1) % 7]

    @property
    def clock_str(self):
        m = int(6 * 60 + self.frac * 16 * 60)
        h, mm = (m // 60) % 24, m % 60
        return f"{(h % 12) or 12}:{mm:02d} {'AM' if h < 12 else 'PM'}"

    def is_full(self, z):
        if z not in LIMIT_FRAC:
            return False
        return self.zcount[z] >= max(6, int(LIMIT_FRAC[z] * self.params["population"]))

    def counts(self):
        c = {"S": 0, "E": 0, "I": 0, "R": 0, "V": 0, "Hosp": 0, "Quar": 0, "Campus": 0}
        for p in self.people:
            c[p.state] += 1
            if p.isolating:
                c["Hosp"] += 1
            if p.quar > 0:
                c["Quar"] += 1
            if not p.away:
                c["Campus"] += 1
        return c

    def rt_estimate(self):
        return statistics.mean(self.secondary_done) if self.secondary_done else None

    def record_day(self):
        c = self.counts()
        rec = dict(
            c,
            day=len(self.history),
            new_cases=self.cum_cases - self.prev_cum,
            cum_cases=self.cum_cases,
            rt=self.rt_estimate(),
        )
        self.prev_cum = self.cum_cases
        self.history.append(rec)
        if c["I"] > self.peak_i:
            self.peak_i, self.peak_day = c["I"], rec["day"]

    def report_case(self, case):
        case.detected = True
        self.log("Detection", case.id, "Case_reported", case.zone)
        if self.rules["isolation"] and case.compliant and not case.isolating:
            case.go_isolate(self)
        if self.rules["tracing"] or self.rules["vax"]:
            self.trace(case)

    def trace(self, case):
        window = TRACE_DAYS * DAY_TICKS
        for cid, t in case.contacts.items():
            if self.tick - t > window or self.rng.random() > TRACE_RATE:
                continue
            c = self.people[cid]
            if c.state in ("I", "R") or c.isolating:
                continue
            if self.rules["tracing"] and c.quar == 0:
                c.quar = QUAR_DAYS * DAY_TICKS
                c.start_leaving(self)
                self.quar_total += 1
                self.log("Intervention", c.id, "Quarantined", c.zone)
            if self.rules["vax"] and c.state == "S":
                c.state = "V"
                self.vax_total += 1
                self.log("Vaccination", c.id, "Vaccinated", c.zone)
        case.contacts.clear()
        self.say(f"Contacts of #{case.id} traced")

    def infect(self, q, src):
        P = self.params
        q.state = "E"
        q.timer = max(3.0, min(21.0, self.rng.gauss(P["incubation_days"], 2.5))) * DAY_TICKS
        q.infected_by, q.infected_day = src.id, self.day
        q.detected = False
        src.secondary += 1
        self.cum_cases += 1
        self.log("Infection", q.id, f"Infected_by_{src.id}", q.zone)
        self.say(f"#{q.id} ({q.college}) infected by #{src.id} @ {q.zone}")

    def transmit(self, dt):
        trace_on = self.rules["tracing"]
        mix, sources = [], []
        for p in self.people:
            if p.away or p.isolating:
                continue
            mix.append(p)
            if p.state == "I" or (trace_on and p.state == "E"):
                sources.append(p)
        if not sources:
            return
        grid = defaultdict(list)
        for p in mix:
            grid[(int(p.x) // CELL, int(p.y) // CELL)].append(p)
        beta = self.params["beta"] * (AWARENESS_FACTOR if self.rules["awareness"] else 1.0) * dt
        r2, rng, tick = CONTACT_R * CONTACT_R, self.rng, self.tick
        for s in sources:
            gx, gy = int(s.x) // CELL, int(s.y) // CELL
            infectious = s.state == "I"
            risk = beta * ZONE_RISK.get(s.zone, 1.0)
            for nx in (gx - 1, gx, gx + 1):
                for ny in (gy - 1, gy, gy + 1):
                    for q in grid.get((nx, ny), ()):
                        if q is s:
                            continue
                        dx, dy = q.x - s.x, q.y - s.y
                        if dx * dx + dy * dy > r2:
                            continue
                        if trace_on:
                            s.contacts[q.id] = tick
                        if infectious and q.state in ("S", "V"):
                            p_inf = risk if q.state == "S" else risk * (1 - VAX_EFFICACY)
                            if rng.random() < p_inf:
                                self.infect(q, s)

    def step(self, dt=1):
        if self.finished:
            return
        prev_day = self.tick // DAY_TICKS
        self.tick += dt
        cur = self.tick // DAY_TICKS
        self.day = min(cur + 1, MAX_DAYS)
        self.frac = (self.tick % DAY_TICKS) / DAY_TICKS
        self.phase = sum(1 for e in PHASE_EDGES if self.frac >= e)
        self.weekend = ((self.day - 1) % 7) >= 5
        for p in self.people:
            p.update(self, dt)
        self.transmit(dt)
        if cur > prev_day:
            self.record_day()
        if self.tick >= MAX_DAYS * DAY_TICKS:
            self.finished = True

    def extinct(self):
        h = self.history[-1]
        return h["E"] + h["I"] == 0

    def location_summary(self):
        by_zone = {k: {"S": 0, "E": 0, "I": 0, "R": 0, "V": 0, "present": 0, "recorded_infections": 0, "recent_events": []} for k in ZONE_RECTS}
        for p in self.people:
            if not p.away and p.zone in by_zone:
                by_zone[p.zone][p.state] += 1
                by_zone[p.zone]["present"] += 1
        for ev in self.events:
            loc = ev.get("location")
            if loc in by_zone:
                if ev.get("event_type") == "Infection":
                    by_zone[loc]["recorded_infections"] += 1
                by_zone[loc]["recent_events"].append(ev)
        for k, info in by_zone.items():
            info["recent_events"] = info["recent_events"][-6:]
            meta = ZONE_RECTS[k]
            info["name"] = meta["name"]
            info["label"] = meta["label"]
            info["kind"] = meta["kind"]
            info["key"] = k
            info["zone_risk"] = ZONE_RISK.get(k)
        return by_zone

    def to_snapshot(self):
        agents = [
            {
                "id": p.id,
                "college": p.college,
                "year": p.year,
                "dorm": p.dorm,
                "state": p.state,
                "state_name": STATE_NAMES[p.state],
                "x": round(p.x, 1),
                "y": round(p.y, 1),
                "zone": p.zone,
                "isolating": p.isolating,
                "quar": p.quar > 0,
                "infected_by": p.infected_by,
                "infected_day": p.infected_day,
                "secondary": p.secondary,
                "days_left": round(p.timer / DAY_TICKS, 1) if p.state in ("E", "I") else None,
            }
            for p in self.people
            if not p.away
        ]
        return {
            "w": W,
            "h": H,
            "cx": CX,
            "cy": CY,
            "zones": ZONE_RECTS,
            "zone_stats": self.location_summary(),
            "state_colors": STATE_COLORS,
            "agents": agents,
            "day": self.day,
            "weekday": self.weekday_name,
            "clock": self.clock_str,
            "phase_name": PHASE_NAMES[self.phase],
            "frac": self.frac,
        }

    def daily_csv_bytes(self):
        buf = io.StringIO()
        keys = ["day", "S", "E", "I", "R", "V", "new_cases", "cum_cases", "Hosp", "Quar", "Campus", "rt"]
        writer = csv.DictWriter(buf, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(self.history)
        return buf.getvalue().encode("utf-8")

    def events_jsonl_bytes(self):
        return ("\n".join(json.dumps(e) for e in self.events) + ("\n" if self.events else "")).encode("utf-8")


def run_batch_scenarios(runs=5, pop=200, base_seed=1000, dt=8):
    summary = []
    curves = {}
    for sc in SCENARIOS:
        cfg = dict(
            population=pop,
            init_infected=5,
            beta_idx=sc["beta_idx"],
            iso_compliance=sc["iso"],
            vax_cov=sc["vax"],
        )
        peaks, totals, attacks, end_days, all_h = [], [], [], [], []
        for k in range(runs):
            sim = Simulation(make_params(cfg), {r: True for r in sc["rules"]}, seed=base_seed + k, verbose=False)
            last_d = 0
            while not sim.finished:
                sim.step(dt)
                if len(sim.history) - 1 != last_d:
                    last_d = len(sim.history) - 1
                    if sim.extinct():
                        break
            h = list(sim.history)
            while len(h) < MAX_DAYS + 1:
                h.append(dict(h[-1], new_cases=0))
            all_h.append(h)
            peaks.append(max(x["I"] for x in h))
            totals.append(sim.cum_cases)
            attacks.append(100.0 * sim.cum_cases / pop)
            end_days.append(len(h) - 1)
        summary.append(
            {
                "Scenario": sc["name"],
                "Peak I (mean)": round(statistics.mean(peaks), 1),
                "Total Cases (mean)": round(statistics.mean(totals), 1),
                "Attack Rate %": round(statistics.mean(attacks), 1),
                "Active Days (mean)": round(statistics.mean(end_days), 1),
            }
        )
        curves[sc["name"]] = [
            {"day": d, "mean_I": round(statistics.mean(h[d]["I"] for h in all_h), 2)}
            for d in range(MAX_DAYS + 1)
        ]
    return summary, curves
