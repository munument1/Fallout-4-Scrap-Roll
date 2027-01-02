"""The songs of the ball and the sounds of the launch. The recordings lie in audio/, see audio/PROVENANCE.md."""
import buildkit as K

MUSIC, SOUNDS = 0x860, 0x8C0
SONGS = ("BigRoll", "Rollout", "ScrapSamba", "CapParade", "CapSwing", "HarborHop", "SundayJunk", "OrbitSoda", "JunkWaltz", "StarMarch")
RINGS = ("Launch", "Thumb", "Gather", "Star")          # in the order of Ring() in the script
# The records name a .wav and the game takes the .xwm beside it, as with its own music.


def sound(name):
    return (K.ROOT/"audio"/f"{name}.xwm").read_bytes()


def made(names, part):
    """A test package may be built before every recording is there, a release may not."""
    return [n for n in names if not part or (K.ROOT/"audio"/f"{n}.xwm").exists()]


def files(part=False):
    return {f"Music/ScrapRoll/Collector/{n}.xwm": sound(n) for n in made(SONGS, part)} | {f"Sound/FX/ScrapRoll/Collector/{n}.xwm": sound(n) for n in made(RINGS, part)}


def records(part=False):
    songs = made(SONGS, part)
    # A wrong number in front of the tracks (K.SELF) leaves the list empty without any message: no music, no error.
    # cycle through the songs in any order, fade what played before, come before everything but the game's own special moments
    rows = [("MUSC", MUSIC, K.fields(EDID=K.z("SRCSongs"), FNAM=K.u(0x24), PNAM=K.P("<HH", 4, 10000), WNAM=K.P("<f", .8),
                                     TNAM=b"".join(K.u(K.SELF | MUSIC + 1 + i) for i in range(len(songs)))), 0)]
    rows += [("MUST", MUSIC + 1 + i, K.fields(EDID=K.z("SRCSong" + n), CNAM=K.u(0x6ED7E048), ANAM=K.z(rf"Data\Music\ScrapRoll\Collector\{n}.wav")), 0) for i, n in enumerate(songs)]
    # effects category, stereo without a place in the world, 3 dB down
    rows += [("SNDR", SOUNDS + i, K.fields(EDID=K.z("SRCRing" + n), CNAM=K.u(0x1EEF540A), GNAM=K.u(0x172A1), ANAM=K.z(rf"Data\Sound\FX\ScrapRoll\Collector\{n}.wav"),
                                           ONAM=K.u(0x7EDCA), LNAM=bytes(4), BNAM=K.P("<bbBBH", 0, 0, 0x80, 0, 300)), 0) for i, n in enumerate(RINGS)]
    return rows
