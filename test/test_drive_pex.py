"""Run python -B test/test_drive_pex.py against the staged Arcade scripts.

The quest, mover and motion code execute from the compiled PEX files. Player
poses, clock readings and engine calls are simulated. These checks do not
measure renderer latency, keyboard delivery, collision or Havok interpolation.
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


class Sample(list):
    """Change the simulated engine pose only between published mover ticks."""
    published = None

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        if key == 7 and self.published:
            self.published()


class Course(vm.Sim):
    """Exercise the quest's actual landing, camera, speed and jump decisions."""

    def __init__(self, stage=1, z=768., x=0., y=0., yaw=0., *, yard=False,
                 radius=None, region=1):
        self.state = initial(vm.RUN)
        self.now = 0.
        self.position = (x, y, z)
        self.yaw = yaw
        self.in_yard = yard
        self.pilot = object()
        self.driver = Mover(self)
        self.speed = 112.
        self.scale = 1.
        self.radius = radius or (520. if stage == 2 else 450.)
        diameter = self.radius*2./69.99125
        grade = max(i for i, d in enumerate(vm.GATES) if d <= diameter)
        self.state.update(pilot=self.pilot, controls=object(), drive=self.driver,
                          gates=list(vm.GATES), grade=grade, diameter=diameter,
                          mapLevel=stage, courseRegion=region, phase=4, radius=self.radius,
                          armReach=141., changed=True, initialGhost=True, initialPerk=True,
                          oldScale=self.scale, speedAV=0x2DA, lever=[0.]*20,
                          radOffset=[0.]*21, socketsX=[0.]*20, socketsY=[0.]*20,
                          socketsZ=[0.]*20)
        self.run("FitGrip")
        self.start()

    def start(self):
        assert self.run("ReadyField", True)
        self.sample = self.state["pathSample"] = Sample(self.state["pathSample"])
        self.run("StartRolling")
        assert self.driver.state["sample"] is self.sample

    def static(self, cls, fn, args):
        if cls.lower() == "scraprollroutes" and fn == "InYard":
            return self.in_yard
        if cls.lower() == "game":
            if fn == "GetCameraState":
                return 0
            if fn in ("ForceFirstPerson", "ForceThirdPerson", "UpdateThirdPerson",
                      "SetGameSettingFloat"):
                return
        if cls.lower() == "utility" and fn in ("Wait", "SetINIFloat"):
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
            if fn == "SetScale":
                self.scale = args[0]
                return
            if fn in ("GetValue", "ModValue"):
                assert args[0] == 0x2DA
                if fn == "GetValue":
                    return self.speed
                self.speed += args[1]
                return
            if fn in ("GetParentCell", "GetWorldSpace", "SetAlpha"):
                return
        if obj is self:
            if fn in ("WaitForView", "KeepHidden", "CheckEvents", "BuildOrb"):
                return True
            if fn in ("Push", "OpenLots", "Seed", "SeedStarters", "Costume"):
                return
        if obj is self.state["controls"]:
            if fn == "EnableMovement":
                assert args == [True]
                return
            if fn in ("Reset", "Delete"):
                return
        if obj is self.driver:
            return self.driver.call(fn, *args)
        return super().method(obj, fn, args)


class Mover(vm.Sim):
    """One timer stack owns the ball while the engine moves the pilot."""

    def __init__(self, course):
        self.course = course
        self.state = initial(vm.DRIVE)
        self.timer = None
        self.recoveries = []
        self.ball_moves = []
        self.stops = 0

    def call(self, fn, *args):
        return self.execute(vm.DRIVE, fn, args)

    def drive(self, poses, intervals=None, *, recover=False):
        c = self.course
        frames = []
        intervals = intervals if intervals is not None else [.05]*len(poses)
        assert len(poses) == len(intervals) and poses
        self.allow_recovery = recover
        self.now = 0.
        self.first_clock = True

        def advance():
            n = len(frames)
            if n == len(poses):
                # Cancel from the actual quest, as a cell transfer would.
                c.run("PauseWorkers")
                return
            c.position = tuple(poses[n][:3])
            c.yaw = poses[n][3]
            self.now += intervals[n]

        def published():
            frames.append(c.sample[:])
            assert c.sample[7] == len(frames)
            advance()

        assert self.timer == 1
        c.sample.published = published
        advance()
        self.call("OnTimer", self.timer)
        c.sample.published = None
        assert not self.state["enabled"] and self.timer is None
        assert len(frames) == len(poses)
        return frames

    def static(self, cls, fn, args):
        if cls.lower() == "utility":
            if fn == "GetCurrentRealTime":
                if self.first_clock:
                    self.first_clock = False
                    return 0.
                return vm.f32(self.now)
            if fn == "Wait":
                return
        return super().static(cls, fn, args)

    def method(self, obj, fn, args):
        c = self.course
        if obj is c.pilot:
            if fn in ("GetAngleX", "GetAngleZ", "GetPositionX", "GetPositionY", "GetPositionZ"):
                return c.method(obj, fn, args)
            if fn == "SetPosition" and self.allow_recovery:
                self.recoveries.append(tuple(args))
                c.position = tuple(args)
                return
            raise AssertionError(f"Unexpected pilot operation {fn}{tuple(args)}")
        assert obj is self
        if fn == "StartTimer":
            self.timer = args[1]
        elif fn == "CancelTimer":
            assert self.timer == args[0]
            self.timer = None
        elif fn == "StopTranslation":
            self.stops += 1
        elif fn in ("TranslateTo", "SetPosition", "SetAngle"):
            assert all(math.isfinite(a) for a in args)
            if fn == "TranslateTo":
                assert args[6] > 0
                self.ball_moves.append(tuple(args))
        else:
            raise AssertionError(f"Unexpected ball operation {fn}")


class DriveTests(unittest.TestCase):
    def test_scale_and_speed_are_live_and_restored_without_stacking(self):
        for radius in (6.3, 51.79, 450.):
            with self.subTest(radius=radius):
                c = Course(0, 300., radius=radius)
                self.assertAlmostEqual(c.scale, .17)
                self.assertGreater(c.speed, 112.)
                speed = c.speed
                c.run("Tune", True)
                self.assertAlmostEqual(c.speed, speed, places=4)
                c.speed += 7.  # An unrelated effect appeared during play.
                c.run("PauseWorkers")
                c.run("LeaveArcade")
                self.assertAlmostEqual(c.scale, 1.)
                self.assertAlmostEqual(c.speed, 119., places=4)
                self.assertEqual(c.state["addedSpeed"], 0.)

    def test_forward_stop_reverse_and_strafe_use_measured_displacement(self):
        for radius in (6.3, 51.79, 450.):
            with self.subTest(radius=radius):
                c = Course(0, 0., yard=True, radius=radius)
                poses = [(0., 4.*n, 0., 0.) for n in range(11)]
                poses += [poses[-1]]*4
                poses += [(0., 40.-4.*n, 0., 0.) for n in range(1, 11)]
                poses += [(4.*n, 0., 0., 0.) for n in range(1, 11)]
                frames = c.driver.drive(poses)
                for pose, a in zip(poses, frames):
                    self.assertEqual(a[22:24], list(pose[:2]))
                    self.assertAlmostEqual(math.hypot(*a[18:22]), 1., places=5)
                self.assertGreater(frames[10][13], 0.)
                self.assertLess(frames[24][13], 0.)
                self.assertGreater(frames[-1][14], 0.)
                self.assertGreater(frames[-1][0], frames[24][0])
                self.assertTrue(c.driver.ball_moves)

    def test_mouse_turns_from_rest_then_moves_in_the_new_direction(self):
        for sign in (-1, 1):
            c = Course(0, 320., yaw=359., radius=51.79)
            angles = [359., 1., 8.*sign % 360., 42.*sign % 360.] + [90.*sign % 360.]*10
            poses = [(0., 0., 320., yaw) for yaw in angles]
            poses += [(6.*n*sign, 0., 320., angles[-1]) for n in range(1, 11)]
            frames = c.driver.drive(poses)
            for pose, a in zip(poses, frames):
                self.assertAlmostEqual((a[15]-pose[3]+180.) % 360.-180., 0., places=4)
            self.assertGreater(frames[1][4], .99)  # 359° to 1° takes the short arc.
            self.assertGreater(sign*frames[len(angles)-1][3], .95)
            self.assertGreater(sign*frames[-1][0], 60.)
            self.assertGreater(frames[-1][13], 0.)

    def test_stalled_clock_does_not_synthesize_more_player_travel(self):
        c = Course(0, 320., radius=51.79)
        poses = [(0., y, 320., 0.) for y in (0., 6., 6., 6., 6., 19., 19.)]
        frames = c.driver.drive(poses, [.05, .05, 0., 0., .41, 2.5, .05])
        self.assertEqual([a[23] for a in frames], [p[1] for p in poses])
        self.assertTrue(all(math.isfinite(v) for a in frames for v in a))

    def test_board_offsets_are_relative_and_do_not_hide_a_fall(self):
        # Include the Yard and legacy flat boards as well as raised maps.
        for stage, deck, region in ((0, 0., 1), (1, 768., 1), (1, 576., 2),
                                    (2, 576., 1), (1, 0., 1), (3, 0., 1)):
            with self.subTest(stage=stage, deck=deck, region=region):
                c = Course(stage, deck, yard=stage == 0, region=region)
                self.assertEqual(c.sample[26], deck)
                heights = (0., -2., 2., 17., 0., -18., -140.)
                frames = c.driver.drive([(0., 0., deck+dz, 0.) for dz in heights])
                for a, dz in zip(frames, heights):
                    foot = 0. if abs(dz) <= 2.6 else dz
                    self.assertAlmostEqual(a[8], foot, places=4)
                    self.assertAlmostEqual(a[2], foot+c.radius+.6, delta=.0001)

    def test_jump_tracks_real_rise_and_landing_and_predicts_only_the_mesh(self):
        for stage, ground, base in ((1, 768., 0.), (2, 576., 0.), (0, 321., 321.)):
            with self.subTest(stage=stage):
                c = Course(stage, ground, radius=51.79)
                c.run("OnKeyDown", 32)
                self.assertEqual(c.sample[25], base)
                self.assertGreater(c.sample[24], 0.)
                heights = (0., 2., 23., 47., 52., 30., 2., 0.)
                frames = c.driver.drive([(0., 0., ground+dz, 0.) for dz in heights])
                for a, dz in zip(frames, heights):
                    self.assertAlmostEqual(a[8], base+dz, places=4)
                    self.assertAlmostEqual(a[2], base+dz+c.radius+.6, delta=.0001)
                self.assertLess(frames[-1][24], frames[0][24])
                self.assertTrue(any(m[2] > frames[2][2]+1. for m in c.driver.ball_moves[:2]))

    def test_recovery_only_outside_the_correct_board_perimeter(self):
        for stage, deck, limit in ((1, 768., 17640.), (1, 576., 12180.),
                                   (2, 576., 12180.), (0, 0., 12180.)):
            for sign in (1., -1.):
                with self.subTest(stage=stage, deck=deck, sign=sign):
                    c = Course(stage, deck, x=sign*limit, y=12., yard=stage == 0)
                    poses = [(sign*limit, 12., deck, 0.),
                             (sign*(limit+1.), 12., deck+17., 0.),
                             (sign*(limit+3.), -sign*(limit+2.), deck, 0.)]
                    frames = c.driver.drive(poses, recover=True)
                    inside = sign*(limit-105.)
                    self.assertEqual(c.driver.recoveries,
                                     [(inside, 12., deck+17.), (inside, -inside, deck)])
                    self.assertEqual(frames[0][22:24], [sign*limit, 12.])
                    self.assertEqual(frames[1][22:24], [inside, 12.])
                    self.assertEqual(frames[2][22:24], [inside, -inside])

    def test_world_coordinates_and_rough_ground_do_not_use_board_rules(self):
        c = Course(0, 2., x=-41668., y=58097., radius=6.3)
        poses = [(-41668., 58097.+i, z, 0.) for i, z in enumerate((2., -2., 13., 16.))]
        frames = c.driver.drive(poses)
        for a, (x, y, z, _) in zip(frames, poses):
            self.assertEqual(a[22:24], [x, y])
            self.assertEqual(a[8], z)
            self.assertAlmostEqual(a[2], z+c.radius+.6, places=4)

    def test_transfer_cancels_old_timer_and_reanchors_new_board(self):
        c = Course(0, 280., x=-41668., y=58097., radius=51.79)
        poses = [(-41668., 58097.+i*4., 280., 0.) for i in range(5)]
        old = c.driver.drive(poses)[-1]
        self.assertTrue(c.driver.stops)
        c.position = (231., 163., 768.)
        c.yaw = 90.
        c.driver.call("OnTimer", 1)
        self.assertEqual(c.sample, old)
        c.state.update(phase=4, mapLevel=1)
        c.start()
        self.assertEqual(c.sample[26], 768.)
        self.assertEqual(c.sample[22:24], [231., 163.])
        self.assertEqual(c.sample[7], 0.)
        carried = c.sample[18:22]
        poses = [(x, 163., 768., 90.) for x in (231., 231., 237., 243., 249.)]
        frames = c.driver.drive(poses)
        self.assertLess(math.dist(carried, frames[1][18:22]), .00002)
        self.assertGreater(math.dist(carried, frames[-1][18:22]), .01)
        self.assertEqual(frames[-1][22:24], [249., 163.])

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


if __name__ == "__main__":
    unittest.main()
