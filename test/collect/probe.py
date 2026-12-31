"""The optional developer-session recipe. For portable reproduction see docs/PROBE.md."""
from isolated import go, ref, street, waitfor

def request(s,f,args=""):
    s.note(f,s.c(f'cqf SRCCollector "SRCProbe.{f}" {args}'))
def main(s):
    street(s,p=(-41668.,58097.,3985.),yaw=200)
    s.c("tgm");s.c("tcai");s.wait(32)
    s.note("src",s.c('help "SRCCollector" 4 QUST'))
    s.note("q",s.c("sqv SRCCollector"))
    request(s,"EquipTest")
    s.wait(80)
    s.note("inv",s.c("player.showinventory"))
    s.shot("gear")
    request(s,"Begin")
    s.wait(90)
    s.note("attached",s.c("sqv SRCCollector"))
    q=waitfor(s,lambda v:v.get('ready','').lower() in ('true','1'))
    def sample(label):
        s.note(label,[s.pos()]+[s.pos(ref(q[k])) for k in ["orb","pin","pivot","twin"] if '(' in q[k]])
        s.shot(label)
    sample("initial")
    x,y,z=s.pos();s.cam((x+280,y-350,z+190),(x,y,z+55));s.shot("firstfree");s.third()
    s.key('W',750,15)
    sample("forward")
    s.c("player.setangle z 65")
    s.wait(18)
    sample("yaw")
    request(s,"Turn")
    s.wait(30)
    sample("turn")
    s.key('W',500,15)
    sample("forward2")
    x,y,z=s.pos();s.cam((x+280,y-350,z+190),(x,y,z+55));s.shot("lastfree")

def run_private_lab():
    # Requires the diagnostic already built with collector/check.py --probe.
    go(main)


if __name__ == "__main__":
    print("Build with python -B collector/check.py --probe and follow docs/PROBE.md.")
