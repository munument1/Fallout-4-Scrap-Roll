Scriptname SRCCollector extends Quest
{The plugin finds and shows things. This script does what has to be saved: the hold and the hat.}

Form[] before
Bool changed
Bool gave
Bool want
Bool busy
Actor[] bodies

Form Function F(Int id) Global
    Return Game.GetFormFromFile(id, "ScrapRollCollector.esp")
EndFunction

; The plugin has checked kind, owner and place. These two can only be asked here.
Function Take(Int id) Global
    ObjectReference thing = Game.GetForm(id) as ObjectReference
    ObjectReference hold = F(0x815) as ObjectReference
    If thing && hold && !thing.IsDisabled() && !thing.IsDeleted() && !thing.IsQuestItem() && !thing.IsActivationBlocked()
        hold.AddItem(thing, 1, true)
    EndIf
EndFunction

; The box itself stays. Only kinds on our two lists leave it, so keys, notes and holotapes stay inside.
Function Empty(Int id) Global
    ObjectReference box = Game.GetForm(id) as ObjectReference
    ObjectReference hold = F(0x815) as ObjectReference
    If box && hold && !box.IsLocked() && !box.IsActivationBlocked()
        box.RemoveItem(F(0x840), -1, true, hold)
        box.RemoveItem(F(0x841), -1, true, hold)
    EndIf
    (F(0x817) as GlobalVariable).SetValue(4)
EndFunction

; The dead wait in our room with all they carry. The array keeps them in the save and the list tells the plugin.
Function Carry(Int id) Global
    SRCCollector me = F(0x800) as SRCCollector
    Actor body = Game.GetForm(id) as Actor
    If me && body && body.IsDead() && !body.IsEssential() && !body.IsPlayerTeammate() && !body.IsDisabled() && !body.IsDeleted()
        me.Lift(body)
    EndIf
EndFunction

Function Lift(Actor body)
    FormList all = F(0x848) as FormList
    If !bodies
        bodies = new Actor[0]
    EndIf
    If bodies.Find(body) < 0
        bodies.Add(body)
        all.AddForm(body)
        body.MoveTo(F(0x815) as ObjectReference, 0.0, 0.0, 0.0, false)
    EndIf
EndFunction

; After a load the plugin needs to see a body once to show it on the ball again.
Function Fetch(Int id) Global
    SRCCollector me = F(0x800) as SRCCollector
    Actor body = Game.GetForm(id) as Actor
    If me && body && me.Has(body)
        body.MoveTo(Game.GetPlayer(), 0.0, 0.0, -3000.0, false)
        Float waited = 0.0
        While waited < 5.0 && !body.Is3DLoaded()
            Utility.Wait(0.1)
            waited += 0.1
        EndWhile
        Utility.Wait(0.7)
        If me.Has(body)
            body.MoveTo(F(0x815) as ObjectReference, 0.0, 0.0, 0.0, false)
        EndIf
    EndIf
EndFunction

Bool Function Has(Actor body)
    Return bodies && bodies.Find(body) >= 0
EndFunction

; Back into the world. The plugin calls this for one after the other.
Function Put(Int id, Float x, Float y, Float z) Global
    SRCCollector me = F(0x800) as SRCCollector
    Actor body = Game.GetForm(id) as Actor
    If me && body && me.Has(body)
        me.Lay(body, x, y, z)
    EndIf
EndFunction

Function Lay(Actor body, Float x, Float y, Float z)
    Actor pilot = Game.GetPlayer()
    bodies.Remove(bodies.Find(body))
    (F(0x848) as FormList).RemoveAddedForm(body)
    body.MoveTo(pilot, x - pilot.GetPositionX(), y - pilot.GetPositionY(), z - pilot.GetPositionZ(), false)
    Float waited = 0.0
    While waited < 4.0 && !body.Is3DLoaded()
        Utility.Wait(0.05)
        waited += 0.05
    EndWhile
    ; It hangs in the air as it was until something wakes it.
    body.ForceAddRagdollToWorld()
    body.ApplyHavokImpulse(0.0, 0.0, -1.0, 20.0)
EndFunction

Function Gone()
    Actor[] all = bodies
    bodies = new Actor[0]
    (F(0x848) as FormList).Revert()
    Int i = 0
    While all && i < all.Length
        If all[i]
            all[i].Disable(false)
            all[i].Delete()
        EndIf
        i += 1
    EndWhile
EndFunction

; Called by the plugin for the key, with what it counted in the hold and the caps that come back for all of it.
Function Ask(Int things, Int dead, Int caps) Global
    SRCCollector me = F(0x800) as SRCCollector
    If me
        me.Choose(things, dead, caps)
    EndIf
EndFunction

; The workshop of the player's own settlement, if he stands in its building area.
ObjectReference Function Shed(Actor pilot)
    ObjectReference[] all = pilot.FindAllReferencesWithKeyword(Game.GetForm(0x54BA7), 20000.0)
    Int i = 0
    While i < all.Length
        ScriptObject mind = all[i].CastAs("WorkshopScript")
        If mind && mind.GetPropertyValue("OwnedByPlayer") as Bool && pilot.IsWithinBuildableArea(all[i])
            Return all[i]
        EndIf
        i += 1
    EndWhile
    Return None
EndFunction

; The plugin waits for the answer in 0x817: 1 up into the sky, 2 into the inventory or the workshop, 3 nothing. 4 comes from Empty.
Function Choose(Int things, Int dead, Int caps)
    GlobalVariable answer = F(0x817) as GlobalVariable
    If things + dead == 0
        (F(0x818) as Message).Show(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        answer.SetValue(3)
        Return
    EndIf
    Actor pilot = Game.GetPlayer()
    ObjectReference hold = F(0x815) as ObjectReference
    ObjectReference shed = Shed(pilot)
    Int question = 0x816
    If shed
        question = 0x819
    EndIf
    Int pick = (F(question) as Message).Show(things, dead, caps, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    If pick == 0
        hold.RemoveAllItems(None, false)
        Bool show = !pilot.IsInCombat() && Raise(pilot)
        answer.SetValue(1)
        Gone()
        If show
            ; The plugin runs the picture and says when it is over. Should it ever fail to, the caps come all the same.
            GlobalVariable scene = F(0x858) as GlobalVariable
            Float waited = 0.0
            While scene.GetValue() == 1.0 && waited < 20.0
                Utility.Wait(0.2)
                waited += 0.2
            EndWhile
            Lower()
        Else
            Utility.Wait(1.8)
        EndIf
        If caps > 0
            pilot.AddItem(Game.GetForm(0xF), caps, false)
        EndIf
    ElseIf pick == 1
        If shed
            ; Money is no use in there.
            Form money = Game.GetForm(0xF)
            Int n = hold.GetItemCount(money)
            If n > 0
                hold.RemoveItem(money, n, true, None)
                pilot.AddItem(money, n, false)
            EndIf
            hold.RemoveAllItems(shed, false)
        Else
            hold.RemoveAllItems(pilot, false)
        EndIf
        answer.SetValue(2)
    Else
        answer.SetValue(3)
    EndIf
EndFunction

; The Star Keeper's stage stands high above the player for the time of the picture. False when he did not get there in time.
Bool Function Raise(Actor pilot)
    Actor keeper = F(0x854) as Actor
    ObjectReference key = F(0x856) as ObjectReference
    ObjectReference fill = F(0x857) as ObjectReference
    If !keeper || !key || !fill
        Return false
    EndIf
    ; The two lights are switched on right here and the plugin takes their shine up. Lights switched on up there stay dark in many interiors.
    key.MoveTo(pilot, 0.0, 0.0, 100.0, false)
    fill.MoveTo(pilot, 0.0, 0.0, 90.0, false)
    key.Enable(false)
    fill.Enable(false)
    ; He himself stays near the player, the plugin draws him up there. Nobody can stand that high without falling.
    keeper.MoveTo(pilot, 0.0, 0.0, 0.0, true)
    keeper.Enable(false)
    Float waited = 0.0
    While waited < 4.0 && !keeper.Is3DLoaded()
        Utility.Wait(0.1)
        waited += 0.1
    EndWhile
    If waited >= 4.0
        Lower()
        Return false
    EndIf
    keeper.SetRestrained(true)
    keeper.SetHeadTracking(false)
    keeper.SetNotShowOnStealthMeter(true)
    (F(0x858) as GlobalVariable).SetValue(1)
    Return true
EndFunction

Function Lower()
    (F(0x858) as GlobalVariable).SetValue(0)
    Int id = 0x854
    While id <= 0x857
        ObjectReference it = F(id) as ObjectReference
        If it
            it.Disable(false)
        EndIf
        id += 1
    EndWhile
EndFunction

; After a load. A save made during the picture has the stage in it.
Function Clear() Global
    SRCCollector me = F(0x800) as SRCCollector
    If me
        me.Lower()
    EndIf
EndFunction

Function Wear(Bool on) Global
    SRCCollector me = F(0x800) as SRCCollector
    If me
        me.Hat(on)
    EndIf
EndFunction

Function Remember(Actor pilot, Form cap, Int pos, Int slot)
    Actor:WornItem old = pilot.GetWornItem(slot, false)
    If old && (old.item as Armor) && old.item != cap && before.Find(old.item, 0) < 0
        before[pos] = old.item
    EndIf
EndFunction

; May be called again while it still runs, when weapons are switched quickly. The last wish counts.
Function Hat(Bool on)
    want = on
    If busy
        Return
    EndIf
    busy = true
    While want != changed
        If want
            PutOn()
        Else
            TakeOff()
        EndIf
    EndWhile
    busy = false
EndFunction

Function PutOn()
    Actor pilot = Game.GetPlayer()
    Form cap = F(0x802)
    before = new Form[2]
    ; 30 and 46, the two places the hat takes
    Remember(pilot, cap, 0, 0)
    Remember(pilot, cap, 1, 16)
    gave = pilot.GetItemCount(cap) == 0
    If gave
        pilot.AddItem(cap, 1, true)
    EndIf
    pilot.EquipItem(cap, false, true)
    changed = true
EndFunction

Function TakeOff()
    Actor pilot = Game.GetPlayer()
    Form cap = F(0x802)
    pilot.UnequipItem(cap, false, true)
    If gave && pilot.GetItemCount(cap) > 0
        pilot.RemoveItem(cap, 1, true, None)
    EndIf
    Int i = 0
    While i < before.Length
        If before[i] && pilot.GetItemCount(before[i]) > 0 && !pilot.IsEquipped(before[i])
            pilot.EquipItem(before[i], false, true)
        EndIf
        i += 1
    EndWhile
    before = None
    changed = false
EndFunction
