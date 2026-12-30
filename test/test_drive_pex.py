"""Offline drive regression. Run python -B test/test_drive_pex.py after staging Arcade.

Use the existing mechanics VM to run the staged quest, mover and motion bytecode.
The engine clock, actor inputs and translation endpoints are simulated. This
checks the targets issued by Papyrus, not renderer timing or Havok interpolation.
"""
import math
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mechanics as vm


def initial(script):
    return {name: vm.default(kind) if value is None else value
            for name, (kind, value) in script.variables.items()}


class Course(vm.Sim):
    """Run the real landing-height decision, shared sample and key handlers."""

    def __init__(self, stage=1, z=768., x=0., y=0., yaw=0.):
        self.state = initial(vm.RUN)
        self.now = 0.
        self.position = (x, y, z)
        self.yaw = yaw
        self.pilot = object()
        self.driver = Mover(self)
        self.radius = 520. if stage == 2 else 450.
        diameter=self.radius*2./69.99125
        grade=max(i for i,d in enumerate(vm.GATES) if d<=diameter)
        self.state.update(pilot=self.pilot, controls=object(), drive=self.driver,
                          gates=list(vm.GATES),grade=grade,diameter=diameter,
                          mapLevel=stage, phase=4, radius=self.radius, armReach=141.,
                          lever=[0.]*20, radOffset=[0.]*21, socketsX=[0.]*20,
                          socketsY=[0.]*20, socketsZ=[0.]*20)
        assert self.run("ReadyField", True)
        self.run("StartRolling")
        self.wheel = self.state["steering"]
        self.sample = self.state["pathSample"]
        assert self.driver.state["sample"] is self.sample
        assert self.driver.state["steering"] is self.wheel

    def static(self, cls, fn, args):
        if cls.lower() == "scraprollroutes" and fn == "InYard":
            return False
        if cls.lower() == "game":
            if fn == "GetCameraState":
                return 0
            if fn in ("ForceFirstPerson", "ForceThirdPerson", "UpdateThirdPerson"):
                return
        if cls.lower() == "utility" and fn == "Wait":
            return
        return super().static(cls, fn, args)

    def method(self, obj, fn, args):
        if obj is self.pilot:
            if fn in ("GetPositionX", "GetPositionY", "GetPositionZ"):
                return self.position["XYZ".index(fn[-1])]
            if fn == "GetAngleZ":
                return self.yaw
            if fn == "GetAngleX":
                return 10.
            if fn in ("GetParentCell", "GetWorldSpace", "SetScale", "SetAlpha"):
                return
        if obj is self:
            if fn in ("WaitForView", "KeepHidden", "CheckEvents", "BuildOrb"):
                return True
            if fn in ("Push", "Tune", "OpenLots", "Seed", "StartTimer"):
                return
        if obj is self.state["controls"] and fn == "EnableMovement":
            return
        if obj is self.driver:
            return self.driver.call(fn, *args)
        return super().method(obj, fn, args)


class Mover(vm.Sim):
    """Keep one OnTimer stack alive through held keys and clock stalls."""

    def __init__(self, course):
        self.course = course
        self.state = initial(vm.DRIVE)
        self.timer = None
        self.actor_moves = []
        self.actor_turns = []
        self.ball_moves = []
        self.frames = []
        self.stopped = []

    def call(self, fn, *args):
        return self.execute(vm.DRIVE, fn, args)

    def drive(self, intervals, keys=None, mouse=False, lag=0):
        # Uppercase presses a key once, lowercase releases it. No repeats.
        self.intervals = intervals
        self.keys = keys or {}
        self.pressed = {}
        self.mouse = mouse
        self.lag = lag
        self.frame = -1
        self.now = 0.
        assert self.timer == 1
        self.call("OnTimer", self.timer)
        assert not self.state["enabled"] and self.timer is None
        assert self.course.sample[7] == len(self.frames) == len(intervals)
        return self.frames

    def clock(self):
        c = self.course
        if self.frame == -1:
            self.frame = 0
            return 0.
        if self.frame:
            self.frames.append((c.position, c.wheel[:], c.sample[:]))
        if self.frame == len(self.intervals):
            # Halt on the next clock read, just as a transfer invalidates
            # an in-flight update. No extra movement may be published.
            self.call("Halt")
            return vm.f32(self.now)
        for key in self.keys.get(self.frame, ""):
            if key.islower():
                held = self.now-self.pressed.pop(key.upper())
                c.run("OnKeyUp", ord(key.upper()), held)
            else:
                self.pressed[key] = self.now
                c.run("OnKeyDown", ord(key))
        self.now += self.intervals[self.frame]
        self.frame += 1
        return vm.f32(self.now)

    def static(self, cls, fn, args):
        if cls.lower() == "utility":
            if fn == "GetCurrentRealTime":
                return self.clock()
            if fn == "Wait":
                return
        return super().static(cls, fn, args)

    def method(self, obj, fn, args):
        c = self.course
        if obj is self and fn == "StartTimer":
            self.timer = args[1]
            return
        if obj is self and fn == "CancelTimer":
            assert self.timer == args[0]
            self.timer = None
            return
        assert obj is self or obj is c.pilot, (obj, fn)
        if fn == "StopTranslation":
            self.stopped.append(obj)
            return
        if fn == "TranslateTo":
            assert all(math.isfinite(a) for a in args) and args[6] > 0
            if obj is self:
                self.ball_moves.append(tuple(args))
            else:
                self.actor_moves.append(tuple(args))
                if len(self.actor_moves) > self.lag:
                    c.position = self.actor_moves[-1-self.lag][:3]
                c.yaw = args[5]
            return
        if obj is c.pilot:
            if fn == "GetAngleZ" and self.mouse:
                # An independent camera can change between translation calls.
                return (137. + self.frame*73.) % 360.
            if fn == "SetAngle":
                self.actor_turns.append(self.frame)
                c.yaw = args[2]
                return
            return c.method(obj, fn, args)
        raise AssertionError(f"Unexpected ball operation {fn}")


class DriveTests(unittest.TestCase):
    def test_reset_consumes_unmatched_pedal_edges(self):
        c = Course()
        c.now=1.
        c.run("OnKeyDown",ord("A"))
        c.run("OnKeyUp",ord("D"),.12)
        self.assertNotEqual(c.state["pedalUp"],c.state["pedalDown"])
        c.run("ReleasePedals")
        self.assertEqual(c.state["pedalUp"],c.state["pedalDown"])
        self.assertEqual(c.wheel[2:9],[0.]*7)
        self.assertEqual(c.wheel[28:31],[0.]*3)
        for i,ch in enumerate("WSAD",2):
            c.now+=.25
            c.run("OnKeyDown",ord(ch))
            self.assertEqual(c.wheel[i],1.)
            c.run("OnKeyUp",ord(ch),.1)
            self.assertEqual(c.wheel[i],0.)

    def test_overlapping_release_cannot_rearm_a_turn(self):
        c = Course()
        c.now=1.
        c.run("OnKeyUp",ord("D"),.07)
        self.assertAlmostEqual(c.wheel[30],.07,places=5)
        # The pressed event can reach the VM after a slow render frame.
        c.now+=.43
        c.run("OnKeyDown",ord("D"))
        self.assertAlmostEqual(c.wheel[30],.07,places=5)
        self.assertEqual(c.wheel[5],0.)
        c.run("OnKeyDown",ord("D"))
        self.assertEqual(c.wheel[5],1.)
        c.run("OnKeyDown",ord("A"))
        self.assertEqual(c.wheel[4:6],[1.,0.])
        c.run("OnKeyUp",ord("A"),.2)
        self.assertEqual(c.wheel[4:6],[0.,0.])
        c.run("OnKeyUp",ord("D"),.43)
        self.assertEqual(c.state["pedalUp"],c.state["pedalDown"])

    def test_duplicate_long_release_allows_another_28_holds(self):
        c = Course()
        for i in range(36):
            c.now = i*2.35+.25
            c.run("OnKeyDown",ord("W"))
            self.assertEqual(c.wheel[2],1.)
            c.now += 1.965
            c.run("OnKeyUp",ord("W"),1.965)
            if i==7:
                c.run("OnKeyUp",ord("W"),1.965)
            self.assertEqual(c.wheel[2],0.)
        self.assertEqual(c.state["discardedReleases"],1)
        self.assertEqual(c.state["pedalDown"][2],36)
        self.assertEqual(c.state["pedalDown"],c.state["pedalUp"])

    def test_old_or_duplicate_release_does_not_steal_a_later_turn(self):
        c = Course()
        c.now=2.
        c.run("OnKeyUp",ord("D"),.11)
        c.now+=1.
        c.run("OnKeyDown",ord("D"))
        self.assertEqual(c.wheel[5],1.)
        c.now+=.15
        c.run("OnKeyUp",ord("D"),.15)
        pending=c.wheel[30]
        c.run("OnKeyUp",ord("D"),.15)
        self.assertEqual(c.wheel[30],pending)
        self.assertEqual(c.state["pedalDown"],c.state["pedalUp"])
        self.assertEqual(c.state["discardedReleases"],2)

    def test_short_turn_between_samples_is_applied_once(self):
        c=Course()
        c.run("OnKeyDown",ord("D"))
        c.run("OnKeyUp",ord("D"),.12)
        final=c.driver.drive([.05]*20)
        self.assertAlmostEqual(final[-1][1][25],.12,places=5)
        self.assertGreater(final[-1][1][0],12.)
        self.assertLess(final[-1][1][0],16.2)
        self.assertEqual(final[-1][1][30],0.)
        self.assertEqual(final[-1][1][7],0.)

    def test_unpaired_release_does_not_block_next_press(self):
        c=Course()
        c.run("OnKeyUp",ord("W"),.11)
        c.run("OnKeyDown",ord("W"))
        self.assertEqual(c.wheel[2],1.)
        c.run("OnKeyUp",ord("W"),.45)
        self.assertEqual(c.wheel[2],0.)

    def test_two_late_throttle_presses_cannot_leave_the_pedal_down(self):
        for key in "WS":
            c=Course()
            c.now=2.
            c.run("OnKeyUp",ord(key),.51)
            c.run("OnKeyUp",ord(key),.30)
            c.now+=.88
            c.run("OnKeyDown",ord(key))
            c.run("OnKeyDown",ord(key))
            self.assertEqual(c.wheel[2:4],[0.,0.])
            self.assertEqual(c.state["pedalDown"],c.state["pedalUp"])
            c.now+=.22
            c.run("OnKeyDown",ord(key))
            self.assertEqual(c.wheel[2 if key=="W" else 3],1.)
            c.now+=.29
            c.run("OnKeyUp",ord(key),.29)
            self.assertEqual(c.wheel[2:4],[0.,0.])

    def test_held_forward_brake_reverse_release(self):
        c = Course()
        frames = c.driver.drive([.05]*52, {0: "W", 16: "S", 23: "w", 37: "s"})
        ys = [p[1] for p, _, _ in frames]
        speeds = [k[6] for _, k, _ in frames]
        self.assertEqual(c.state["inputCount"], 2)
        self.assertTrue(all(b > a for a, b in zip(ys[:15], ys[1:16])))
        self.assertAlmostEqual(speeds[15], 1.)
        self.assertTrue(all(a >= b >= 0 for a, b in zip(speeds[15:22], speeds[16:23])))
        self.assertEqual(speeds[21:24], [0.]*3)
        self.assertAlmostEqual(speeds[36], -.59, places=5)
        self.assertLess(ys[36], ys[23]-100.)
        self.assertEqual(speeds[-1], 0.)
        self.assertEqual(ys[-1], ys[-3])
        self.assertEqual(c.wheel[2:6], [0.]*4)
        self.assertAlmostEqual(c.wheel[26], 1.05, places=5)
        self.assertGreater(frames[15][2][13], 0.)
        self.assertLess(frames[36][2][13], 0.)
        self.assertIn(c.pilot, c.driver.stopped)
        self.assertIn(c.driver, c.driver.stopped)
        c.driver.call("OnTimer", 1)
        self.assertEqual(c.sample[7], 52)

    def test_steering_ignores_mouse_and_respects_key_up(self):
        def turn(key, mouse):
            c = Course()
            return c.driver.drive([.05]*28, {0: "W", 3: key, 13: key.lower(), 23: "w"}, mouse)
        right = turn("D", False)
        self.assertEqual(turn("D", True), right)
        left = turn("A", True)
        self.assertGreater(right[-1][0][0], 100.)
        self.assertLess(left[-1][0][0], -100.)
        self.assertAlmostEqual(right[-1][0][0], -left[-1][0][0], delta=.05)
        self.assertAlmostEqual(right[-1][0][1], left[-1][0][1], delta=.05)
        for frames in (left, right):
            self.assertTrue(all(0 <= wheel[0] < 360 for _, wheel, _ in frames))
            self.assertEqual(frames[-1][1][7], 0.)
            self.assertAlmostEqual(frames[-1][1][0], frames[-1][2][15], places=4)
        # Control case: with the wheel disabled, the same mouse readings
        # really do feed the motion script's target heading.
        passive = Course()
        passive.wheel[1] = 0.
        frames = passive.driver.drive([.05]*3, mouse=True)
        self.assertNotEqual(frames[0][2][15], frames[-1][2][15])
        self.assertFalse(passive.driver.actor_moves)

    def test_moving_turn_never_overrides_translation_with_setangle(self):
        for key,sign in (("D",1),("A",-1)):
            moving = Course(1, 768.)
            frames = moving.driver.drive([.095]*26, {0:"W", 5:key, 12:key.lower(), 21:"w"}, lag=2)
            self.assertFalse(moving.driver.actor_turns)
            self.assertGreater(sign*frames[-1][0][0], 100.)
            self.assertGreater(frames[-1][0][1], 90.)
            still = Course(1, 768.)
            still.driver.drive([.095]*16, {0:key, 7:key.lower()})
            self.assertTrue(still.driver.actor_turns)
            self.assertFalse(still.driver.actor_moves)

    def test_landing_nudge_preserves_attitude_until_the_first_deliberate_turn_or_roll(self):
        for key in ("W","A"):
            c=Course()
            c.wheel[11]=0.
            q=[.6,.8,0.,0.]
            c.sample[18:22]=q
            clock=c.driver.clock
            def nudge():
                if c.driver.frame in (2,5):
                    x,y,z=c.position
                    c.position=(x+47.,y+14.,z)
                return clock()
            c.driver.clock=nudge
            frames=c.driver.drive([.11]*21,{9:key,15:key.lower()})
            self.assertGreater(frames[8][2][0],90.)
            for _,_,s in frames[:9]:
                self.assertLess(math.dist(q,s[18:22]),.00002)
            self.assertGreater(math.dist(q,frames[-1][2][18:22]),.04)

    def test_transfer_halts_drive_before_camera_can_take_over(self):
        class ExitCourse(Course):
            def method(self,obj,fn,args):
                if obj is self.driver and fn == "Halt":
                    self.when_halted.append(self.wheel[1])
                if obj is self and fn == "CancelTimer":
                    return
                return super().method(obj,fn,args)
        c=ExitCourse()
        c.when_halted=[]
        c.run("PauseWorkers")
        self.assertEqual(c.when_halted,[1.])
        self.assertEqual(c.wheel[1],0.)
        self.assertFalse(c.driver.state["enabled"])

    def test_travel_keeps_the_same_surface_and_tilt_relative_to_the_pilot(self):
        # Express the working world quaternion in the new driver's frame.
        def relative(a):
            t = math.radians(a[5]) / 2.
            c, s = math.cos(t), math.sin(t)
            w,x,y,z = a[18:22]
            return (c*w-s*z,c*x-s*y,c*y+s*x,c*z+s*w)
        for seed in ((0.,1.,0.,0.),(.5,-.5,.5,.5),(.15,-.91,.16,-.32),
                     (math.sqrt(.5),0.,math.sqrt(.5),0.)):
            c = Course(1,768.,yaw=351.)
            a = c.state["pathSample"]
            a[18:22] = [x/math.sqrt(sum(b*b for b in seed)) for x in seed]
            a[5]=351.
            base = relative(a)
            for heading in (46., 0., 270., 89.99, 180., 359.91, 0., 351.) * 4:
                prev = c.state["pathSample"]
                prev[9],prev[13],prev[14],prev[24]=18.,11.,19.,1.
                c.yaw=heading
                c.run("AnchorView")
                a=c.state["pathSample"]
                self.assertIsNot(a,prev)
                self.assertAlmostEqual(a[5],heading,places=4)
                self.assertLess(min(math.dist(base,relative(a)),
                                    math.dist(base,tuple(-x for x in relative(a)))),.00002)
                self.assertEqual([a[i] for i in (9,13,14,24)],[0.]*4)
                self.assertTrue(all(math.isfinite(a[i]) for i in (6,16,17)))
        c.state["pathSample"]=None
        c.run("AnchorView")
        self.assertEqual(c.state["pathSample"][18:22],[0.]*4)

    def test_outdoor_turn_keeps_feet_on_the_same_street_tile(self):
        for key,sign in (("A",-1),("D",1)):
            c = Course(1,768.)
            c.wheel[11] = 0.
            c.driver.state["sample"][26] = 0.
            start = c.position
            c.driver.drive([.08]*18,{0:key,7:key.lower()})
            self.assertTrue(c.driver.actor_moves)
            self.assertFalse(c.driver.actor_turns)
            self.assertTrue(all(a[:3] == start and a[7] > 0. for a in c.driver.actor_moves))
            self.assertEqual(c.position, start)
            self.assertGreater(sign*((c.yaw+180.)%360.-180.), 18.)

    def test_held_target_accumulates_during_delayed_position_reports(self):
        normal, delayed = Course(2, 576.), Course(2, 576.)
        normal.driver.drive([.05]*20, {0: "W"})
        frames = delayed.driver.drive([.05]*20, {0: "W"}, lag=2)
        self.assertEqual(frames[1][0][1], 0.)
        self.assertGreater(frames[1][2][23], 0.)
        self.assertLess(delayed.position[1], normal.position[1])
        self.assertEqual([cmd[:3] for cmd in normal.driver.actor_moves],
                         [cmd[:3] for cmd in delayed.driver.actor_moves])
        self.assertEqual(delayed.sample[22:24], normal.sample[22:24])

    def test_idle_deck_correction_and_street_level_ball(self):
        for stage, deck in ((1, 768.), (2, 576.), (1, 0.), (2, 0.), (3, 0.)):
            for dz in (-18., 12., -2., 2.):
                with self.subTest(stage=stage, deck=deck, displacement=dz):
                    c = Course(stage, deck, x=21., y=-33.)
                    self.assertEqual(c.sample[26], deck)
                    c.position = (21., -33., deck+dz)
                    keys = {0: "D"} if dz < 0 else {}
                    c.driver.drive([.05]*3, keys)
                    if abs(dz) > 2.6:
                        self.assertEqual(len(c.driver.actor_moves), 1)
                        self.assertEqual(c.driver.actor_moves[0][:3], (21., -33., deck))
                    else:
                        self.assertFalse(c.driver.actor_moves)
                    self.assertEqual(c.sample[8], 0.)
                    self.assertAlmostEqual(c.sample[2], c.radius+.6, places=4)
                    if keys:
                        self.assertTrue(c.driver.ball_moves)
                    for move in c.driver.ball_moves:
                        self.assertAlmostEqual(move[2], c.radius+.6, places=4)

    def test_deck_motion_clamps_xy_without_lifting_the_ball(self):
        for stage,deck,limit in ((1,768.,17640.),(2,576.,12180.),(1,576.,12180.)):
            c = Course(stage, deck, y=limit-25.)
            c.position = (0., limit-25., deck-12.)
            c.driver.drive([.05]*14, {0: "W"})
            self.assertEqual(c.position, (0., limit, deck))
            self.assertTrue(all(move[2] == deck and 0 < move[6] <= 1480 for move in c.driver.actor_moves))
            self.assertAlmostEqual(c.sample[2], c.radius+.6, places=4)

    def test_jump_guard_deep_fall_and_world_height(self):
        for stage, start, displacement, keys, foot in (
            (1, 768., 40., {0: " "}, 40.), (2, 576., -140., {}, -140.),
            (0, 300., 16., {}, 316.),
        ):
            c = Course(stage, start)
            c.position = (0., 0., start+displacement)
            c.driver.drive([.05]*2, keys)
            self.assertFalse(c.driver.actor_moves)
            self.assertAlmostEqual(c.sample[8], foot, places=4)
            self.assertAlmostEqual(c.sample[2], foot+c.radius+.6, places=4)

    def test_shared_clock_ticks_do_not_multiply_held_input(self):
        c = Course()
        frames = c.driver.drive([0., 0., 0., 0., .05, .05], {0: "W"})
        self.assertGreater(frames[1][0][1], 0.)
        self.assertEqual(frames[1][0], frames[3][0])
        self.assertAlmostEqual(frames[3][1][10], .032, places=6)
        self.assertAlmostEqual(c.wheel[10], .1, places=6)
        self.assertEqual(c.wheel[15], 0.)
        self.assertGreater(c.position[1], frames[3][0][1])


if __name__ == "__main__":
    unittest.main()
