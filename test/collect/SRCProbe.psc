Scriptname SRCProbe extends Quest

Actor pilot
ObjectReference orb
ObjectReference pin
ObjectReference anchor
ObjectReference pivot
ObjectReference twin
Bool hasAttach
Bool hasRoot
Bool ready
Bool hasPelvis
Bool hasCom

Form Function F(Int id)
    Return Game.GetFormFromFile(id,"ScrapRollCollector.esp")
EndFunction

Function Begin()
    pilot = Game.GetPlayer()
    hasAttach = pilot.HasNode("REF_ATTACH_NODE")
    hasRoot = pilot.HasNode("Root")
    hasPelvis = pilot.HasNode("Pelvis")
    hasCom = pilot.HasNode("COM")
    Float a = pilot.GetAngleZ()
    Float x = pilot.GetPositionX() + 94.0 * Math.Sin(a) - 66.0 * Math.Cos(a)
    Float y = pilot.GetPositionY() + 94.0 * Math.Cos(a) + 66.0 * Math.Sin(a)
    Float z = pilot.GetPositionZ() + 62.0
    orb = pilot.PlaceAtMe(F(0x810),1,false,true,true)
    orb.SetPosition(x,y,z)
    orb.SetAngle(0,0,a)
    orb.EnableNoWait(false)
    Utility.Wait(0.3)
    anchor = orb.PlaceAtNode("REF_ATTACH_NODE",F(0x811),1,false,false,true,true)
    Utility.Wait(0.2)
    pin = orb.PlaceAtNode("SRPin0",F(0x810),1,false,false,true,true)
    If pin
        pin.SetScale(0.30)
    EndIf
    Utility.Wait(0.15)
    orb.AttachTo(pilot)
    pivot = pilot.PlaceAtNode("Root",F(0x812),1,false,false,true,true)
    Utility.Wait(0.25)
    If pivot
        twin = pivot.PlaceAtNode("SRPin0",F(0x810),1,false,false,true,true)
    EndIf
    ready = true
EndFunction

Function Turn()
    orb.SetAngle(90,0,pilot.GetAngleZ())
EndFunction

Function EquipTest()
    pilot = Game.GetPlayer()
    pilot.AddItem(F(0x801),1,true)
    pilot.AddItem(F(0x802),1,true)
    Utility.Wait(0.1)
    pilot.EquipItem(F(0x801),false,true)
    pilot.EquipItem(F(0x802),false,true)
    pilot.DrawWeapon()
EndFunction
