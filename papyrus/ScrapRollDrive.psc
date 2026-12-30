Scriptname ScrapRollDrive extends ObjectReference
; One mover per active ball. The quest manages pickups on a separate stack.
Actor subject
Float[] sample
Bool flatBoard
Float[] lever
Float[] pivot
Float[] normalX
Float[] normalY
Float[] normalZ
Float distance
Float height
Bool tall
Bool enabled
Int revision

Function Tune(Float reach, Float r, Bool raised)
    distance = reach
    height = r
    tall = raised
EndFunction

Function Begin(Actor who, Float reach, Float r, Float[] shared, Float[] tips, Float[] mounts, Float[] sx, Float[] sy, Float[] sz, Bool raised, Bool board)
    If enabled
        Return
    EndIf
    revision += 1
    sample = shared
    flatBoard = board
    subject = who
    distance = reach
    height = r
    tall = raised
    lever = tips
    pivot = mounts
    normalX = sx
    normalY = sy
    normalZ = sz
    enabled = true
    StartTimer(0.01,1)
EndFunction

Function Halt()
    enabled = false
    revision += 1
    CancelTimer(1)
    StopTranslation()
EndFunction

Event OnTimer(Int id)
    If !enabled
        Return
    EndIf
    Actor p = subject
    Int seq = revision
    Float[] a = sample
    Float[] s = new Float[12]
    Float deck = 0.0
    If a.Length > 26
        deck = a[26]
    EndIf
    Float oldX = a[0]
    Float oldY = a[1]
    Float oldZ = a[2]
    Float vx = 0
    Float vy = 0
    Float before = Utility.GetCurrentRealTime()
    Float smooth = 0.10
    Bool settle = false
    Int steps = a[7] as Int
    ; Only the ball is driven. Fallout owns the character controller and
    ; advances the locomotion animation even when this stack is busy.
    Bool board = flatBoard
    Float edge = 12180.0
    If deck > 680.0
        edge = 17640.0
    EndIf
    Float aim = p.GetAngleZ()
    ScrapRollMotion.Start(a,s,p.GetPositionX(),p.GetPositionY(),aim,distance,height)
    While enabled && seq == revision
        aim = p.GetAngleZ()
        Float px = p.GetPositionX()
        Float py = p.GetPositionY()
        Float now = Utility.GetCurrentRealTime()
        Float dt = now-before
        before = now
        If dt >= 0.02 && dt <= 0.50
            smooth = dt*0.52 + smooth*0.48
        EndIf
        Float r = height
        Float foot = p.GetPositionZ()-deck
        If board
            ; The board is a physical floor. Ignore only its tiny resting
            ; offset. Preserve airborne motion, falling and landing.
            If foot >= -2.6 && foot <= 2.6 && a[24] <= 0.0
                foot = 0.0
            EndIf
            ; The collision wall is just outside this band. Only recover
            ; an escaped pilot, never chase a moving player with TranslateTo.
            If px > edge || px < -edge || py > edge || py < -edge
                If px > edge
                    px = edge - 105.0
                ElseIf px < -edge
                    px = 105.0 - edge
                EndIf
                If py > edge
                    py = edge - 105.0
                ElseIf py < -edge
                    py = 105.0 - edge
                EndIf
                If enabled && seq == revision && p == subject
                    p.SetPosition(px,py,foot+deck)
                EndIf
            EndIf
        EndIf
        Float front = distance
        Bool highGrip = tall
        Float oldA = a[6]
        Float oldB = a[16]
        Float oldC = a[17]
        If !enabled || seq != revision
            Return
        EndIf
        Float previous = a[8]
        ScrapRollMotion.Step(a,s,lever,pivot,normalX,normalY,normalZ,px,py,foot,aim,front,r,dt,highGrip)
        Float x = a[0]
        Float y = a[1]
        Float z = foot+r+0.6+a[9]
        a[8] = foot
        a[2] = z
        If a[24] > 0.0
            a[24] = a[24]-dt
            z += ScrapRollMotion.JumpLead(foot,previous,a[25],dt,r)
        EndIf
        Float dx = x-oldX
        Float dy = y-oldY
        Float dz = z-oldZ
        Float d2 = dx*dx+dy*dy+dz*dz
        If enabled && seq == revision
            If d2 > 0.005 || settle || oldA != a[6] || oldB != a[16] || oldC != a[17]
                Float predict = 0.0
                ; Keep horizontal anticipation out of sudden turns and cell transfers.
                If dx*vx+dy*vy > 0.1 && d2 < 14400 + 0.75*r*r && a[11]*a[11] < 36.0
                    predict = 0.58
                EndIf
                Float step = Math.Sqrt(d2)
                Float speed = (step*1.20 + 3.2)/smooth
                If speed < 145
                    speed = 145
                EndIf
                If a[24] > 1.23 && foot > previous+5.0 && foot > a[25]+5.0 && dz > 4.0 && dz < 270.0
                    ; The first interval includes stationary time. Get to the
                    ; first two measured positions without damping takeoff.
                    Float catchup = 690.0 + 0.68*r
                    If speed < catchup
                        speed = catchup
                    Else
                        speed = speed*1.35
                    EndIf
                EndIf
                If step > r*3.4 + 420.0
                    StopTranslation()
                    SetPosition(x,y,z)
                    SetAngle(a[6],a[16],a[17])
                ElseIf enabled
                    TranslateTo(x + predict*dx,y + predict*dy,z,a[6],a[16],a[17],speed,0)
                EndIf
                settle = predict > 0
                oldX = x
                oldY = y
                oldZ = z
                vx = dx
                vy = dy
                If dt <= 0.0
                    Utility.Wait(0.012)
                EndIf
            Else
                vx = 0
                vy = 0
                Utility.Wait(0.016)
            EndIf
            steps += 1
            a[7] = steps
        EndIf
    EndWhile
EndEvent

; Keep actor-side native calls together. The main quest services movement,
; travel, HUD and scoring stacks and need not re-enter between each read.
Float[] Function ReadBody(Actor body, ActorValue concealment) Global
    If !body || body.IsDisabled() || body.IsDeleted() || !body.Is3DLoaded() || (concealment && body.GetValue(concealment) > 0.0)
        Return None
    EndIf
    Float scale = body.GetScale()
    If scale <= 0.0
        Return None
    EndIf
    Float[] a = new Float[8]
    a[0] = scale
    a[1] = body.GetWidth()
    a[2] = body.GetLength()
    a[3] = body.GetHeight()
    a[4] = body.GetPositionX()
    a[5] = body.GetPositionY()
    a[6] = body.GetPositionZ()
    If body.IsDead()
        a[7] = 1.0
    EndIf
    Return a
EndFunction

Bool Function CanRide(Actor source, Actor pilot) Global
    If source && source.IsCreated() && source.Is3DLoaded() && !source.IsDeleted() && !source.IsDisabled() && source.IsAIEnabled() && !source.IsDead()
        Return source.GetParentCell() == pilot.GetParentCell() || (source.GetWorldSpace() && source.GetWorldSpace() == pilot.GetWorldSpace())
    EndIf
    Return false
EndFunction

ObjectReference Function BodyPivot(Actor model, Form art) Global
    ObjectReference holder = model.PlaceAtMe(art,1,false,true,true)
    If holder
        holder.SetPosition(model.GetPositionX(),model.GetPositionY(),model.GetPositionZ())
        holder.SetAngle(0.0,0.0,0.0)
        holder.EnableNoWait(false)
        Int count = 0
        While !holder.Is3DLoaded() && count < 40
            Utility.Wait(0.02)
            count += 1
        EndWhile
    EndIf
    Return holder
EndFunction

Function FitBody(Actor model, ObjectReference holder, ObjectReference basis, Float[] q, Float x, Float y, Float z) Global
    model.AttachTo(holder)
    ScrapRollMotion.WriteAngles(q)
    holder.SetAngle(q[6],q[16],q[17])
    holder.SetPosition(basis.GetPositionX()+x,basis.GetPositionY()+y,basis.GetPositionZ()+z)
EndFunction

; Compare worn slots without repeatedly taking the running quest lock.
; Stop as soon as this attachment is released. Only the visual owns these items.
Function MatchOutfit(Actor source, Actor copy, Actor pilot, Actor[] mounted, Int ix) Global
    If !source || !copy || copy == source || copy == pilot
        Return
    EndIf
    Form[] owned = copy.GetInventoryItems()
    Int n = 0
    While owned && n < owned.Length && mounted[ix] == copy
        Form old = owned[n]
        If old && (old as Armor || old as Weapon) && copy.IsEquipped(old) && !source.IsEquipped(old)
            copy.UnequipItem(old,false,true)
        EndIf
        n += 1
    EndWhile
    Form[] worn = new Form[32]
    n = 0
    While n < 32 && mounted[ix] == copy
        Actor:WornItem piece = source.GetWornItem(n,false)
        If piece && piece.item && worn.Find(piece.item,0) < 0
            Form part = piece.item
            worn[n] = part
            If !copy.GetItemCount(part)
                copy.AddItem(part,1,true)
            EndIf
            ObjectMod[] mods = source.GetWornItemMods(n)
            Int j = 0
            While mods && j < mods.Length && mounted[ix] == copy
                If mods[j]
                    copy.AttachModToInventoryItem(part,mods[j])
                EndIf
                j += 1
            EndWhile
            If !copy.IsEquipped(part)
                copy.EquipItem(part,false,true)
            EndIf
        EndIf
        n += 1
    EndWhile
    Form[] items = source.GetInventoryItems()
    n = 0
    While items && n < items.Length && mounted[ix] == copy
        Form extra = items[n]
        If extra && (extra as Weapon || extra as Armor) && source.IsEquipped(extra) && !copy.IsEquipped(extra)
            If !copy.GetItemCount(extra)
                copy.AddItem(extra,1,true)
            EndIf
            copy.EquipItem(extra,false,true)
        EndIf
        n += 1
    EndWhile
EndFunction
