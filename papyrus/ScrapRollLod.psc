Scriptname ScrapRollLod Hidden

; One cache per active map. The caller serializes Tick and Hide on ScanField.
; 0 is the live selector. 1 and 2 retain both maps' paired lists for resets.
; 3..34 are active lots, followed by their Near and Far markers at +32/+64.
; 99..127 suppress recently collected lots while NoWait requests take effect.
Form[] Function Start(Int stage) Global
    If stage != 1 && stage != 2
        Return None
    EndIf
    FormList selected = Game.GetFormFromFile(0x79E000+0x1A10+stage,"ScrapRoll.esp") as FormList
    If !selected || selected.GetSize() == 0
        Return None
    EndIf
    Form[] cache = new Form[128]
    cache[0] = selected
    cache[stage] = selected
    cache[3-stage] = Game.GetFormFromFile(0x79E000+0x1A10+3-stage,"ScrapRoll.esp")
    Return cache
EndFunction

; Only a persistent lot with its original base is eligible. Resolve the other
; map's list on a late reset even if the player has already left both boards.
Bool Function Paired(Form[] cache, ObjectReference lot) Global
    Int id = lot.GetFormID()
    Int band = Math.LogicalAnd(id,0x00FFF000) - 0x79E000
    If band != 0x6000 && band != 0x7000
        Return false
    EndIf
    Int stage = band/4096-5
    FormList selector
    If cache
        selector = cache[stage] as FormList
    Else
        selector = Game.GetFormFromFile(0x79E000+0x1A10+stage,"ScrapRoll.esp") as FormList
    EndIf
    Form base = lot.GetBaseObject()
    Return selector && base && id == base.GetFormID()+8192 && selector.HasForm(base)
EndFunction

Function Evict(Form[] cache, Int i) Global
    Int last = cache.Find(None,3)-1
    If last < 3 || last > 34
        last = 34
    EndIf
    If i != last
        cache[i] = cache[last]
        cache[i+32] = cache[last+32]
        cache[i+64] = cache[last+64]
    EndIf
    cache[last] = None
    cache[last+32] = None
    cache[last+64] = None
EndFunction

Function Recede(Form[] cache, Int i) Global
    ObjectReference lot = cache[i] as ObjectReference
    ObjectReference closeRef = cache[i+32] as ObjectReference
    ObjectReference farRef = cache[i+64] as ObjectReference
    If closeRef
        closeRef.DisableNoWait(false)
    EndIf
    If farRef
        If lot && !lot.IsDisabled() && cache[i] == lot
            farRef.EnableNoWait(false)
        Else
            farRef.DisableNoWait(false)
        EndIf
    EndIf
    If cache[i] == lot
        Evict(cache,i)
    EndIf
EndFunction

; The two markers are independent persistent siblings of the collectible.
; Their children's XESP links follow them. Never toggle a child directly.
Bool Function Approach(Form[] cache, ObjectReference lot, Int i) Global
    If lot.IsDisabled()
        Return false
    EndIf
    Int id = lot.GetFormID()
    Form base = lot.GetBaseObject()
    If !base || id != base.GetFormID()+8192
        Return false
    EndIf
    ObjectReference closeRef = Game.GetForm(id+0x4000) as ObjectReference
    ObjectReference farRef = Game.GetForm(id+0x6000) as ObjectReference
    If !cache[0] || !closeRef || !farRef || cache[i] || cache.Find(lot,3) >= 0
        Return false
    EndIf
    cache[i+32] = closeRef
    cache[i+64] = farRef
    cache[i] = lot
    farRef.DisableNoWait(false)
    If cache[0] && cache[i] == lot
        closeRef.EnableNoWait(false)
    EndIf
    Return true
EndFunction

Function Tick(Form[] cache, ObjectReference ball, Float radius) Global
    If !cache || !cache[0] || !ball
        Return
    EndIf
    ; The sphere's centre rises with its radius. Preserve a horizontal band
    ; of nearby streets and an additional 650 units before demoting them.
    Float reach = 1360.0+radius*0.60
    If reach > 1850.0
        reach = 1850.0
    EndIf
    Float z2 = radius*radius
    Int moves = 0
    Int i = 3
    ObjectReference[] outer
    If cache[3]
        Float outRange = reach+650.0
        outer = ball.FindAllReferencesOfType(cache[0],Math.Sqrt(outRange*outRange+z2))
        ; Free one stale slot first. A teleport must not starve new arrivals.
        While i < 35 && cache[0] && cache[i] && moves < 1
            If !outer || outer.Find(cache[i] as ObjectReference,0) < 0
                Recede(cache,i)
                moves += 1
            Else
                i += 1
            EndIf
        EndWhile
    EndIf
    Int free = cache.Find(None,3)
    If cache[0] && free >= 3 && free < 35
        ObjectReference[] inner = ball.FindAllReferencesOfType(cache[0],Math.Sqrt(reach*reach+z2))
        Int n = 0
        While inner && n < inner.Length && moves < 2 && free < 35 && cache[0]
            ObjectReference hit = inner[n]
            If hit && cache.Find(hit,3) < 0 && Approach(cache,hit,free)
                moves += 1
                free += 1
            EndIf
            n += 1
        EndWhile
    EndIf
    ; A second departure is affordable only when no arrival used its slot.
    While moves == 1 && i < 35 && cache[0] && cache[i] && outer
        If outer.Find(cache[i] as ObjectReference,0) < 0
            Recede(cache,i)
            moves += 1
        Else
            i += 1
        EndIf
    EndWhile
EndFunction

; An aligned local ID table lets a surveyed cell retire an old pair without
; fetching every reference's world position from the VM. Keep compact slots
; in exactly the same order as Evict. Only ScanField touches this table.
Function ForgetKey(Form[] cache, Int[] keys, Int i) Global
    If keys && i >= 3 && i < 35
        Int last = cache.Find(None,3)-1
        If last < 3 || last > 34
            last = 34
        EndIf
        keys[i] = keys[last]
        keys[last] = 0
    EndIf
EndFunction

; Distances are to the current centre. The exit band is deliberately wider
; than the entry band so a short reverse does not churn the same street.
; Spare budget goes to the closest missing district first.
Int Function IndexedTick(Form[] cache, Int[] keys, Int[] localIDs, Float[] distSq, Int count, Float reach, Int prefix) Global
    If !cache || !cache[0] || !keys || !localIDs || !distSq
        Return 0
    EndIf
    Int moves = 0
    Int i = 3
    While i < 35 && cache[i] && cache[0] && moves < 1
        Int hitAt = localIDs.Find(keys[i],0)
        If hitAt < 0 || hitAt >= count
            ForgetKey(cache,keys,i)
            Recede(cache,i)
            moves += 1
        Else
            i += 1
        EndIf
    EndWhile
    Int free = cache.Find(None,3)
    While cache[0] && moves < 2 && free >= 3 && free < 35
        Int best = -1
        Float closest = reach*reach
        i = 0
        While i < count
            If localIDs[i] > 0 && distSq[i] <= closest && keys.Find(localIDs[i],3) < 0
                best = i
                closest = distSq[i]
            EndIf
            i += 1
        EndWhile
        If best < 0
            Return moves
        EndIf
        Int key = localIDs[best]
        ObjectReference found = Game.GetForm(prefix+key+8192) as ObjectReference
        If found && cache[0] && cache.Find(found,3) < 0 && Approach(cache,found,free)
            keys[free] = key
            free += 1
        Else
            localIDs[best] = 0
        EndIf
        moves += 1
    EndWhile
    Return moves
EndFunction

Function Hide(Form[] cache, ObjectReference lot) Global
    If !lot
        Return
    EndIf
    Int i = -1
    If cache
        i = cache.Find(lot,3)
    EndIf
    ObjectReference closeRef
    ObjectReference farRef
    If i >= 3 && i < 35
        closeRef = cache[i+32] as ObjectReference
        farRef = cache[i+64] as ObjectReference
        Evict(cache,i)
    ElseIf Paired(cache,lot)
        Int id = lot.GetFormID()
        closeRef = Game.GetForm(id+0x4000) as ObjectReference
        farRef = Game.GetForm(id+0x6000) as ObjectReference
    Else
        Return
    EndIf
    If cache && i < 99
        Int slot = cache.Find(None,99)
        If slot < 0
            slot = 127
            While slot > 99
                cache[slot] = None
                slot -= 1
            EndWhile
        EndIf
        cache[slot] = lot
    EndIf
    If closeRef
        closeRef.DisableNoWait(false)
    EndIf
    If farRef
        farRef.DisableNoWait(false)
    EndIf
EndFunction

Function Restore(Form[] cache, ObjectReference lot) Global
    If !lot || !Paired(cache,lot)
        Return
    EndIf
    If cache
        Int i = cache.Find(lot,3)
        If i >= 99
            cache[i] = None
        ElseIf i >= 3 && i < 35
            Evict(cache,i)
        EndIf
    EndIf
    Int id = lot.GetFormID()
    ObjectReference closeRef = Game.GetForm(id+0x4000) as ObjectReference
    ObjectReference farRef = Game.GetForm(id+0x6000) as ObjectReference
    If closeRef
        closeRef.DisableNoWait(false)
    EndIf
    If farRef
        farRef.EnableNoWait(false)
    EndIf
EndFunction

Function Stop(Form[] cache) Global
    If cache
        cache[0] = None
        While cache[3]
            Recede(cache,3)
        EndWhile
    EndIf
EndFunction
