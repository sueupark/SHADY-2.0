import unittest
from types import SimpleNamespace

from shady.decision.controller import DEFAULTS, Controller, optimize


class EnergyTests(unittest.TestCase):
    def setUp(self):
        self.weather = SimpleNamespace(
            wind=1, blocked=False, fault=False, manual=None, rain=0, lux=90000
        )
        self.ctrl = Controller()
        self.t = 0
        self.current = 0

    def run_for(self, seconds, pred=70, agreement=1, tuning=DEFAULTS):
        people = [{"state": "waiting", "x": 5, "y": 7, "overhead_clear": True, "speed": 0}] if pred else []
        for i in range(seconds):
            r = self.ctrl.advance(
                self.current,
                pred,
                agreement,
                people,
                self.weather,
                self.t // 60,
                self.t % 60 >= 46,
                60 - self.t % 60,
                1,
                tuning,
            )
            self.current = r["applied"]
            self.t += 1
        return r

    def test_empty_overrides_hold(self):
        self.run_for(10)
        self.weather.empty = True
        self.assertEqual(self.run_for(1, 0)["decision"], "RETRACT")
        self.assertEqual(self.run_for(9, 0)["applied"], 0)

    def test_between_queues(self):
        for _ in range(6):
            self.run_for(40)
            result = self.run_for(20, 0)
            self.assertEqual(result["decision"], "HOLD")
            self.assertGreater(result["applied"], 0)
        self.assertEqual(result["movements"], 1)
        self.assertEqual(self.run_for(10, 0)["decision"], "RETRACT")
        self.assertEqual(self.run_for(9, 0)["applied"], 0)

    def test_clearance_and_gap(self):
        self.weather.manual = 100
        passer = dict(x=3.6, y=8.4, vx=1.5, state="passing")
        def tick(pos, people):
            return self.ctrl.advance(pos, 70, 1, people, self.weather, 0, False, 10, .25)
        self.assertEqual(tick(0, [passer])["safety"], "Pedestrian in opening path")
        self.weather.obstacles = [(5, 8.2, 6, 8.6)]
        self.assertEqual(tick(0, [])["safety"], "Object in opening path")
        self.weather.obstacles = []
        for _ in range(2):
            self.assertEqual(tick(0, [])["applied"], 0)
        self.assertGreater(tick(0, [])["applied"], 0)
        self.weather.manual = None
        self.setUp()
        self.run_for(10)
        for _ in range(119):
            self.assertEqual(tick(self.current, [passer])["decision"], "HOLD")
        self.assertEqual(tick(self.current, [passer])["safety"], "Pedestrian in closing path")
        for _ in range(2):
            self.assertEqual(tick(self.current, [])["decision"], "HOLD")
        self.assertEqual(tick(self.current, [])["decision"], "RETRACT")

    def test_safety_overrides_hold_and_manual(self):
        for k, v in [("wind", 14), ("blocked", True), ("fault", True)]:
            self.setUp()
            self.run_for(10)
            self.weather.manual = 100
            setattr(self.weather, k, v)
            self.assertEqual(self.run_for(1)["decision"], "HOLD")
            self.assertGreater(self.run_for(4)["applied"], 0)

    def test_short_demand_and_low_agreement(self):
        self.assertEqual(self.run_for(1)["applied"], 0)
        self.assertEqual(self.run_for(5, agreement=0.1)["approved"], 0)
        self.assertEqual(self.run_for(200, 0)["applied"], 0)

    def test_rain_longer_than_timeout(self):
        self.weather.rain = 5
        self.run_for(12)
        self.assertEqual(self.run_for(650, 0)["applied"], 0)
        self.weather.rain = 0
        self.assertEqual(self.run_for(9, 0)["applied"], 0)

    def test_minimum_hold_and_cost(self):
        tune = DEFAULTS.model_copy(update={"idle_s": 5})
        self.run_for(10, tuning=tune)
        self.assertGreater(self.run_for(275, 70, tuning=tune)["applied"], 0)
        self.assertEqual(self.run_for(39, 0, tuning=tune)["applied"], 0)
        self.assertGreater(optimize(65, [], 50, 0), optimize(65, [], 50, 0.3))

    def test_no_signal_only_movement(self):
        self.assertEqual(self.run_for(1300, 0)["movements"], 0)

    def test_deadband_reversal(self):
        self.ctrl.direction = -1
        self.ctrl.goal = 50
        self.ctrl.confirmed = 20
        self.ctrl.smooth = 60
        tune = DEFAULTS.model_copy(update={"movement_penalty": 0})
        self.assertEqual(self.ctrl.choose(50, 60, [], 0, tune, True)[0], 50)
        self.ctrl.direction = 1
        self.assertEqual(self.ctrl.choose(50, 60, [], 0, tune, True)[0], 60)

    def test_manual_and_paused(self):
        self.weather.manual = 60
        self.run_for(5, 0)
        self.assertEqual(self.current, 60)
        self.weather.manual = 0
        result = self.ctrl.advance(60, 0, 1, [], self.weather, 0, False, 10, 0)
        self.assertEqual(result["applied"], 60)
        self.assertEqual(result["decision"], "HOLD")
        self.assertEqual(self.run_for(1, 0)["decision"], "RETRACT")

    def test_cancel_partial_manual_command(self):
        self.weather.manual = 100
        self.assertEqual(self.run_for(1)["applied"], 12.5)
        self.weather.manual = None
        self.assertEqual(self.run_for(1, 0)["approved"], 0)

    def test_cycle_evidence_anticipates(self):
        for _ in range(2):
            self.run_for(30)
            self.run_for(30, 0)
        self.run_for(52, 0)
        self.weather.manual = 0
        self.run_for(3, 0)
        self.weather.manual = None
        self.assertEqual(self.run_for(1, 0)["reason"], "No waiting pedestrians")


class Comparisons(unittest.TestCase):
    def test_identical_safety_and_travel(self):
        for policy in ["Adaptive", "Fixed", "Reactive"]:
            ctrl = Controller(policy)
            c = SimpleNamespace(
                manual=None, blocked=False, wind=0, fault=False, rain=0, lux=95000
            )
            points = [{"state": "waiting", "x": 5, "y": 7, "overhead_clear": True, "speed": 0}]
            pos = travel = 0
            for i in range(80):
                c.wind = 20 if i >= 40 else 0
                step = ctrl.advance(pos, 70, 1, points if i < 44 else [], c, 0, False, 12, 0.25)
                travel += abs(step["applied"] - pos)
                self.assertLessEqual(abs(step["applied"] - pos), 3.125)
                if c.wind:
                    self.assertNotEqual(step["decision"], "EXTEND")
                pos = step["applied"]
            self.assertEqual(pos, 0)
            self.assertEqual(step["movements"], 2)
            self.assertAlmostEqual(step["travel"], travel)

    def test_flow_change_preserves_history(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from shady.api.crosswalk import Input, Session
        from shady.learning.corrections import Corrections

        with TemporaryDirectory() as d:
            store = Corrections(Path(d) / "test.db", Path(d) / "test.joblib")
            c = Input(
                session="flow",
                lux=87500,
                temperature=31,
                humidity=57,
                rain=0,
                wind=3,
                arrivals=12,
                red=24,
            )
            sess = Session(c, None)
            for _ in range(90):
                r = sess.step(c, store, None, False)
            self.assertGreater(r["applied"], 0)
            c.empty = True
            held = sess.step(c, store, None, False)
            self.assertEqual(held["waiting"], r["waiting"])
            self.assertGreater(held["applied"], 0)
            ids = {p["id"] for p in r["people"]}
            for _ in range(96):
                result = sess.step(c, store, None, False)
                if result["decision"] == "RETRACT":
                    self.assertFalse(any(3.95 <= p["x"] <= 7.55 and 6.5 <= p["y"] <= 8.8
                                         for p in result["people"]))
                now = {p["id"] for p in result["people"]}
                self.assertTrue(now <= ids)
                ids = now
            self.assertFalse(ids)
            self.assertEqual(result["applied"], 0)


class AdditionalCoverage(unittest.TestCase):
    def test_increase_only_when_sustained(self):
        for wet in (False, True):
            ctrl = Controller()
            ctrl.goal = pos = 40
            ctrl.hold_age = 1
            weather = SimpleNamespace(
                wind=0,
                blocked=False,
                fault=False,
                manual=None,
                rain=8 if wet else 0,
                lux=85000,
            )
            people = [dict(state="waiting", x=5, y=8 if wet else 7, speed=0, overhead_clear=True)]
            for t in range(1, 11):
                state = ctrl.advance(pos, 65, 1, people, weather, 0, False, 12, 1)
                if wet or t < 2:
                    self.assertEqual(state["decision"], "HOLD")
                pos = state["applied"]
            if wet:
                self.assertEqual(pos, 40)
                continue
            self.assertGreaterEqual(pos, 75)
            self.assertEqual(state["motion_start"], 40)
            weather.rain = 0
            self.assertEqual(
                ctrl.advance(pos, 0, 1, [], weather, 0, True, 5, 1)["decision"], "HOLD"
            )

    def test_deeper_row_extends_active_stroke_and_held_sheet(self):
        weather = SimpleNamespace(wind=0, blocked=False, fault=False, manual=None, rain=0, lux=85000)
        front = dict(state="waiting", x=5, y=8, dwell=2, speed=0, overhead_clear=True)
        back = dict(front, y=7.35)
        for start in (0, 15, 35):
            ctrl = Controller()
            ctrl.goal = 35 if start else 0
            ctrl.hold_age = 1
            result = ctrl.advance(start, 30, 1, [front]*6 + [back], weather, 0, False, 12, .25)
            self.assertGreaterEqual(result["approved"], 70)
            self.assertEqual(result["applied"], start + 3.125)

    def test_auto_stages_only_clear_steps(self):
        weather = SimpleNamespace(wind=0, blocked=False, fault=False, manual=None, rain=0, lux=85000)
        people = [dict(state="waiting", x=5, y=7.35, dwell=2, speed=0, overhead_clear=True),
                  dict(state="passing", x=6, y=7.35)]
        ctrl = Controller()
        pos = 0
        for i in range(24):
            result = ctrl.advance(pos, 70, 1, people, weather, 0, False, 12, .25)
            pos = result["applied"]
            self.assertGreater(8.5 - pos * .02, 7.35 + .30)
        self.assertGreater(pos, 0)
        self.assertEqual(result["decision"], "HOLD")
        people.pop()
        for i in range(16):
            pos = ctrl.advance(pos, 70, 1, people, weather, 0, False, 12, .25)["applied"]
        self.assertGreaterEqual(pos, 70)

    def test_mid_cycle_rush_admissions(self):
        from shady.api.crosswalk import Input, Session
        c = Input(session="switch", lux=80000, temperature=25, humidity=50,
                  rain=0, wind=0, arrivals=12, red=24)
        session = Session(c, None)
        previous = {}
        peak = 0
        for tick in range(230):
            c.rush = 65 <= tick < 178
            people = session.simulate(tick / 4, c)
            rush = {p["id"]: p["x"] for p in people if -1000000 < p["id"] <= -500000}
            peak = max(peak, len(rush))
            self.assertLessEqual(len(rush.keys() - previous.keys()), 1)
            for k, x in rush.items():
                origin = previous.get(k, 0 if (-k) % 2 else 12)
                self.assertLessEqual(abs(x - origin), 0.326)
            previous = rush
        self.assertEqual(peak, 8)
        self.assertFalse(previous)

    def test_rush_and_row_capacity(self):
        from shady.api.crosswalk import actors, Input
        from collections import Counter
        c = Input(session="rush", lux=85000, temperature=27, humidity=60,
                  rain=0, wind=1, arrivals=16, red=36, rush=True, vary_arrivals=True)
        people = actors(30, c)
        rows = Counter(y for k, x, y in people if k >= 0)
        self.assertEqual(sum(k < 0 for k,x,y in people), 13)
        self.assertEqual(sorted(rows.values())[-2:], [6, 6])
        self.assertIn(min(rows.values()), (2, 3, 4))
        self.assertEqual(len(set((x,y) for k,x,y in people)), len(people))
        c.arrivals, c.rush, c.vary_arrivals = 7, False, False
        layouts = {tuple(y for k,x,y in actors(30 + 50*i,c) if k >= 0) for i in range(6)}
        self.assertGreater(len(layouts), 1)

    def test_closing_obstruction_all_modes(self):
        for manual, wind in [(0,0), (None,0), (90,18)]:
            c = SimpleNamespace(manual=manual, wind=wind, blocked=False,
                                fault=False, empty=True, rain=0, lux=80000)
            for people, objects in [([], [(5,7.5,6,7.8)]),
                                    ([dict(x=5,y=7.5,state="passing")], [])]:
                c.obstacles = objects
                result = Controller().advance(75,0,1,people,c,0,True,10,.25)
                self.assertEqual(result["applied"],75)
                self.assertIn("closing path", result["safety"])

    def test_side_routes(self):
        from shady.api.crosswalk import actors, Input
        from shady.occupancy.layout import SITE, inside

        c = Input(
            session="test",
            lux=80000,
            temperature=25,
            humidity=50,
            rain=0,
            wind=0,
            arrivals=0,
            red=24,
        )
        from shady.perception.behavior import Behavior
        behavior = Behavior()
        directions = set()
        for tick in range(80):
            t = tick * 0.25
            for p in behavior.update(t, actors(t, c)):
                if p["id"] > -1000000:
                    continue
                x, y = p["x"], p["y"]
                self.assertTrue(inside(SITE["sidewalk"], x, y))
                self.assertFalse(inside(SITE["ramp"], x, y))
                _, base, _, depth = SITE["canopy"]
                self.assertGreater(base + depth - y, 0.30)
                if tick and inside(SITE["canopy"], x, y):
                    self.assertNotEqual(p["state"], "waiting")
                    if p["state"] == "passing":
                        directions.add(p["vx"] > 0)
        self.assertEqual(directions, {True, False})

    def test_swept_separation(self):
        from itertools import combinations
        from shady.api.crosswalk import actors, Input
        from shady.perception.crowd import Crowd, SPACING
        from shady.perception.behavior import Behavior

        c = Input(session="crowd", lux=80000, temperature=25, humidity=50,
                  rain=0, wind=0, arrivals=16, red=24)
        crowd, behavior = Crowd(), Behavior()
        previous = {}
        for i in range(456):
            t = i / 4
            tracks = crowd.update(t, actors(t, c))
            if t >= 10:
                self.assertGreaterEqual(len(tracks), 5)
            for person in behavior.update(t, tracks):
                if person["id"] < 0:
                    self.assertNotEqual(person["state"], "waiting")
            for (k, x, y), (j, u, v) in combinations(tracks, 2):
                a, b = previous.get(k, (x, y))
                d, e = previous.get(j, (u, v))
                for f in (0, .25, .5, .75, 1):
                    dx = (a - d) * (1 - f) + (x - u) * f
                    dy = (b - e) * (1 - f) + (y - v) * f
                    self.assertGreaterEqual(dx ** 2 + dy ** 2, SPACING ** 2 - 1e-9)
            previous = crowd.positions

    def test_variable_arrivals_and_clear_route(self):
        from shady.api.crosswalk import actors, Input
        from shady.occupancy.layout import SITE, inside
        c = Input(session="random", lux=80000, temperature=25, humidity=50,
                  rain=0, wind=0, arrivals=12, red=24, vary_arrivals=True)
        counts = set()
        for i in range(20):
            t = i * (c.red + c.walk_s) + 23
            tracks = actors(t, c)
            self.assertEqual(tracks, actors(t, c))
            counts.add(sum(k >= 0 for k, x, y in tracks))
            for k, x, y in tracks:
                if k < 0:
                    self.assertTrue(inside(SITE["route"], x, y))
                    self.assertFalse(inside(SITE["canopy"], x, y))
        self.assertTrue(min(counts) >= 4 and max(counts) <= 12)
        self.assertGreater(len(counts), 3)

    def test_uniform_queue_without_backtracking(self):
        from shady.api.crosswalk import actors, Input
        from shady.perception.crowd import Crowd
        from shady.occupancy.layout import SITE, inside

        for red in (10, 24, 46):
            c = Input(session="rows", lux=80000, temperature=25, humidity=50,
                      rain=0, wind=0, arrivals=16, red=red, vary_rows=False)
            crowd = Crowd()
            previous = {}
            for tick in range(red * 4):
                t = tick / 4
                positions = crowd.update(t, actors(t, c))
                for k, x, y in positions:
                    if k < 0:
                        continue
                    if k in previous:
                        self.assertGreaterEqual((x - previous[k][0]) * (1 if k % 2 == 0 else -1), 0)
                        self.assertEqual(y, previous[k][1])
                    previous[k] = x, y
            self.assertEqual([previous[k][0] for k in range(6)],
                             [5.5, 6.0, 5.0, 6.5, 4.5, 7.0])
            self.assertEqual(len(set(previous.values())), 16)
            self.assertEqual(len({y for x, y in previous.values()}), 3)
            for x, y in previous.values():
                self.assertTrue(inside(SITE["canopy"], x, y))
                self.assertAlmostEqual(x * 2, round(x * 2))
                self.assertTrue(any(abs(y - row) < 1e-8 for row in (8.0, 7.35, 6.7)))
