Scriptname SRCCollector extends Quest
{The plugin finds and shows things. This script does what has to be saved: the hold and the hat.}

Form[] before
Bool changed
Bool gave
Bool want
Bool busy
Int rest        ; points left over from the last time, 100 make a Star Token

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

; Called by the plugin for the key, with what it counted in the hold.
Function Ask(Int things, Int points) Global
    SRCCollector me = F(0x800) as SRCCollector
    If me
        me.Choose(things, points)
    EndIf
EndFunction

; The plugin waits for the answer in 0x817: 1 up into the sky, 2 into the inventory, 3 nothing. 4 comes from Empty.
Function Choose(Int things, Int points)
    GlobalVariable answer = F(0x817) as GlobalVariable
    If things == 0
        (F(0x818) as Message).Show(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        answer.SetValue(3)
        Return
    EndIf
    Actor pilot = Game.GetPlayer()
    ObjectReference hold = F(0x815) as ObjectReference
    Int total = rest + points
    Int pick = (F(0x816) as Message).Show(things, points, total / 100, total % 100, 0.0, 0.0, 0.0, 0.0, 0.0)
    If pick == 0
        answer.SetValue(1)
        rest = total % 100
        ; Caps are never burned.
        Form caps = Game.GetForm(0xF)
        Int money = hold.GetItemCount(caps)
        If money > 0
            hold.RemoveItem(caps, money, true, pilot)
        EndIf
        hold.RemoveAllItems(None, false)
        Utility.Wait(1.8)
        If total >= 100
            pilot.AddItem(F(0x804), total / 100, false)
        EndIf
        (F(0x819) as Message).Show(rest, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    ElseIf pick == 1
        hold.RemoveAllItems(pilot, false)
        answer.SetValue(2)
    Else
        answer.SetValue(3)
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
