Scriptname ScrapRollRoutes Hidden
; This file is generated from verified game records by build_routes.py.
; The route helpers use only stock game calls.

Int Function Count() Global
    Int total = 10
    If Game.IsPluginInstalled("DLCCoast.esm")
        total += 1
    EndIf
    If Game.IsPluginInstalled("DLCNukaWorld.esm")
        total += 2
    EndIf
    Return total
EndFunction

Int Function Slot(Int index) Global
    If index < 0 || index >= Count()
        Return -1
    EndIf
    If index >= 10 && !Game.IsPluginInstalled("DLCCoast.esm")
        Return index + 1
    EndIf
    Return index
EndFunction

String Function Label(Int index) Global
    Int number = Slot(index)
    If number == 0
        Return "Current location"
    ElseIf number == 1
        Return "Sanctuary Hills"
    ElseIf number == 2
        Return "Red Rocket"
    ElseIf number == 3
        Return "Starlight Drive-In"
    ElseIf number == 4
        Return "Diamond City"
    ElseIf number == 5
        Return "Goodneighbor"
    ElseIf number == 6
        Return "Concord"
    ElseIf number == 7
        Return "Boston Common"
    ElseIf number == 8
        Return "The Institute"
    ElseIf number == 9
        Return "DC Security Office"
    ElseIf number == 10
        Return "Far Harbor"
    ElseIf number == 11
        Return "Nuka-Town USA"
    ElseIf number == 12
        Return "Nuka-Town Market"
    EndIf
    Return ""
EndFunction

Form Function Lookup(Int fid, Int addon) Global
    If addon == 1
        If Game.IsPluginInstalled("DLCCoast.esm")
            Return Game.GetFormFromFile(fid, "DLCCoast.esm")
        EndIf
    ElseIf addon == 2
        If Game.IsPluginInstalled("DLCNukaWorld.esm")
            Return Game.GetFormFromFile(fid, "DLCNukaWorld.esm")
        EndIf
    ElseIf addon == 3
        ; The route tables keep Yard-local IDs. Relocate once at the file lookup.
        If Game.IsPluginInstalled("ScrapRoll.esp")
            Return Game.GetFormFromFile(fid + 0x79E000, "ScrapRoll.esp")
        EndIf

    ElseIf addon == 0
        Return Game.GetForm(fid)
    EndIf
    Return None
EndFunction

ObjectReference Function Anchor(Int fid, Int baseId, Int addon) Global
    ObjectReference target = Lookup(fid, addon) as ObjectReference
    If !target || target.IsDeleted() || target.IsDisabled()
        Return None
    EndIf
    ; All selected door and marker base types are from Fallout4.esm.
    If target.GetBaseObject() != Game.GetForm(baseId)
        Return None
    EndIf
    Return target
EndFunction

Bool Function PairOpen(Int outerId, Int outerBase, Int innerId, Int innerBase, Int addon) Global
    ObjectReference outer = Anchor(outerId, outerBase, addon)
    If !outer || outer.IsLocked()
        Return false
    EndIf
    ObjectReference inner = Anchor(innerId, innerBase, addon)
    Return inner && !inner.IsLocked()
EndFunction

Float Function RangeSquared(Float dx, Float dy) Global
    Return dx * dx + dy * dy
EndFunction

Bool Function Landed(Actor playerRef, WorldSpace targetWorld, Cell targetCell, Float x, Float y, Float z) Global
    Cell current = playerRef.GetParentCell()
    If !current || !current.IsAttached() || !playerRef.Is3DLoaded()
        Return false
    EndIf
    If targetCell
        If current != targetCell || !current.IsInterior()
            Return false
        EndIf
    ElseIf !targetWorld || current.IsInterior() || playerRef.GetWorldSpace() != targetWorld
        Return false
    EndIf
    Float dz = playerRef.GetPositionZ() - z
    If dz > 240.0 || dz < -240.0
        Return false
    EndIf
    Return RangeSquared(playerRef.GetPositionX() - x, playerRef.GetPositionY() - y) <= 90000.0
EndFunction

Bool Function MovePlayer(Int refId, Int baseId, Int worldId, Int cellId, Int addon, Bool leaving, Float dx, Float dy, Float dz, Float facing) Global
    If !Game.IsPluginInstalled("ScrapRoll.esp")
        Return false
    EndIf
    Actor playerRef = Game.GetPlayer()
    ObjectReference target = Anchor(refId, baseId, addon)
    If !playerRef || !target
        Return false
    EndIf
    If playerRef.IsInScene() || playerRef.IsDead() || playerRef.IsBleedingOut() || playerRef.IsUnconscious() || playerRef.GetSitState() != 0
        Return false
    EndIf
    If !Game.IsMovementControlsEnabled() || Game.IsVATSPlaybackActive() || (!leaving && playerRef.IsInCombat())
        Return false
    EndIf
    If baseId != 0x34 && !leaving && target.IsLocked()
        Return false
    EndIf
    WorldSpace destWorld
    Cell destCell
    If cellId != 0
        destCell = Lookup(cellId, addon) as Cell
        If !destCell
            Return false
        EndIf
    Else
        destWorld = Lookup(worldId, addon) as WorldSpace
        If !destWorld
            Return false
        EndIf
    EndIf
    Float expectedX = target.GetPositionX() + dx
    Float expectedY = target.GetPositionY() + dy
    Float expectedZ = target.GetPositionZ() + dz
    ; The dedicated wrapper checks entrance triggers, calls the guarded player MoveTo,
    ; then refreshes temporary primitives after the loading screen.
    ScrapRollArcade.Warp(target.GetFormID(), dx, dy, dz, leaving, facing)
    Int attempts = 0
    While attempts < 45
        If Landed(playerRef, destWorld, destCell, expectedX, expectedY, expectedZ)
            Return true
        EndIf
        Utility.Wait(0.1)
        attempts += 1
    EndWhile
    Return false
EndFunction

; The numbers are fixed destinations after Slot() has resolved the DLC order.
; A new landing is checked before anchor resolution or the Arcade preflight.
Bool Function Allowed(Int number, Float diameter) Global
    If number == 0
        Return true
    ElseIf !(diameter > 0.0)
        Return false
    ElseIf number == 4 || number == 5 || number == 10 || number == 11
        Return diameter < 650.0
    ElseIf number == 8
        Return diameter < 9.0
    ElseIf number == 9
        Return diameter <= 1.30
    ElseIf number == 12
        Return diameter <= 1.60
    EndIf
    Return number == 1 || number == 2 || number == 3 || number == 6 || number == 7
EndFunction

Bool Function Jump(Int number, Bool leaving, Float diameter = 0.45) Global
    If !leaving && !Allowed(number, diameter)
        If number == 12
            Debug.Notification("Nuka-Town Market has a 1.60 m entrance limit.")
        ElseIf number == 9
            Debug.Notification("DC Security Office has a 1.30 m entrance limit.")
        ElseIf number == 8
            Debug.Notification("The Institute requires a ball under 9 m.")
        ElseIf number == 4 || number == 5 || number == 10 || number == 11
            Debug.Notification("Town entry requires a ball under 650 m.")
        EndIf
        Return false
    EndIf
    ; The rear netting blocks a large third-person camera at the dock marker.
    ; The second stretch of the same boardwalk is clear of the rail.
    If number == 10 && diameter >= 1.40 && diameter < 24.0
        Return MovePlayer(0x005C7C, 0x34, 0x000B0F, 0, 1, leaving, 225.0, 224.0, 16.0, -1.0)
    EndIf
    If number == 1
        Return MovePlayer(0x06623E, 0x34, 0x00003C, 0x000000, 0, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 2
        Return MovePlayer(0x1647E8, 0x34, 0x00003C, 0x000000, 0, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 3
        Return MovePlayer(0x0FBA50, 0x34, 0x00003C, 0x000000, 0, leaving, -94.0, -85.0, 8.0, 338.0)
    ElseIf number == 4
        Return MovePlayer(0x01CAD7, 0x34, 0x000F94, 0x000000, 0, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 5
        Return MovePlayer(0x022627, 0x34, 0x054BD5, 0x000000, 0, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 6
        Return MovePlayer(0x247313, 0x34, 0x00003C, 0x000000, 0, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 7
        Return MovePlayer(0x078DB3, 0x34, 0x00003C, 0x000000, 0, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 8
        Return MovePlayer(0x16349A, 0x34, 0x000000, 0x02A199, 0, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 9
        Return Door(9, diameter)
    ElseIf number == 10
        Return MovePlayer(0x005C7C, 0x34, 0x000B0F, 0x000000, 1, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 11
        Return MovePlayer(0x049117, 0x34, 0x00290F, 0x000000, 2, leaving, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 12
        Return MovePlayer(0x0557FE, 0x34, 0x053C58, 0x000000, 2, leaving, -192.0, 0.0, 0.0, -1.0)
    EndIf
    Return false
EndFunction

; Compatibility entry for existing callers that have no ball yet.
Bool Function Go(Int index) Global
    Return GoAtSize(index, 0.45)
EndFunction

Bool Function GoAtSize(Int index, Float diameter) Global
    Int number = Slot(index)
    If number == 0
        ScrapRollArcade.Prepare()
        Return true
    EndIf
    ; The rear gate clips the scaled third-person camera against the wall.
    ; Use the open street only for menu starts. E still uses the real gate.
    If number == 5 && diameter >= 1.40 && Allowed(number,diameter)
        Return MovePlayer(0x022627, 0x34, 0x054BD5, 0, 0, false, 632.0, -122.0, 24.0, 91.67)
    EndIf
    Return Jump(number, false, diameter)
EndFunction

Bool Function Escape() Global
    If Anchor(0x000FBA50, 0x34, 0)
        Return Jump(3, true)
    ElseIf Anchor(0x0006623E, 0x34, 0)
        Return Jump(1, true)
    ElseIf Anchor(0x001647E8, 0x34, 0)
        Return Jump(2, true)
    EndIf
    Return false
EndFunction

; Manual F7 only. Large balls need a clear camera and a separate cell.
; Smaller balls can also reach the yard from the outdoor recovery point.
Bool Function Emergency(Float diameter) Global
    Actor playerRef = Game.GetPlayer()
    If !playerRef || !Game.IsPluginInstalled("ScrapRoll.esp")
        Return Escape()
    EndIf
    Cell current = playerRef.GetParentCell()
    If !current || !current.IsAttached() || !playerRef.Is3DLoaded()
        Return Escape()
    EndIf
    If diameter >= 9.0 && !InYard() && Anchor(0x801, 0x34, 3)
        Return MovePlayer(0x801, 0x34, 0, 0x800, 3, true, 0.0, 0.0, 0.0, -1.0)
    EndIf
    If current.IsInterior()
        Return Escape()
    EndIf
    WorldSpace commonwealth = Lookup(0x3C, 0) as WorldSpace
    If !commonwealth || playerRef.GetWorldSpace() != commonwealth
        Return Escape()
    EndIf
    ObjectReference marker = Anchor(0x000FBA50, 0x34, 0)
    If !marker || marker.GetWorldSpace() != commonwealth
        Return Escape()
    EndIf
    Float dz = playerRef.GetPositionZ() - marker.GetPositionZ() - (8.0)
    ; Measure the second press from the actual recovery point.
    Float dx = playerRef.GetPositionX() - marker.GetPositionX() - (-94.0)
    Float dy = playerRef.GetPositionY() - marker.GetPositionY() - (-85.0)
    If dz >= -180.0 && dz <= 180.0 && RangeSquared(dx, dy) <= 122500.0
        Return MovePlayer(0x801, 0x34, 0, 0x800, 3, true, 0.0, 0.0, 0.0, -1.0)
    EndIf
    Return Escape()
EndFunction

; The practice yard has its own front-page button. It does not shift the original picker.
Bool Function InYard() Global
    Actor playerRef = Game.GetPlayer()
    Cell yardCell = Lookup(0x800, 3) as Cell
    Return playerRef && yardCell && playerRef.GetParentCell() == yardCell
EndFunction

Bool Function Yard() Global
    If !Game.IsPluginInstalled("ScrapRoll.esp")
        Debug.Notification("Scrap Yard is unavailable.")
        Return false
    EndIf
    Return MovePlayer(0x801, 0x34, 0, 0x800, 3, InYard(), 0.0, 0.0, 0.0, -1.0)
EndFunction

Int Function MapCell(Int level) Global
    If level == 1
        Return 0x1000
    ElseIf level == 2
        Return 0x1300
    ElseIf level == 3
        Return 0x1600
    ElseIf level == 4
        Return 0x3001
    ElseIf level == 5
        Return 0x3301
    ElseIf level == 6
        Return 0x3601
    ElseIf level == 7
        Return 0x3901
    EndIf
    Return 0
EndFunction

Bool Function InMap(Int level) Global
    Int targetId = MapCell(level)
    If targetId == 0
        Return false
    EndIf
    Cell target = Lookup(targetId,3) as Cell
    Return target && target == Game.GetPlayer().GetParentCell()
EndFunction

Bool Function ToMap(Int level, Int entry) Global
    Int targetId = MapCell(level)
    If targetId == 0 || entry < 0 || entry > 2 || (level >= 3 && entry > 0)
        Return false
    EndIf
    Return MovePlayer(targetId+1+entry,0x34,0,targetId,3,true,0.0,0.0,0.0,-1.0)
EndFunction

Int Function ExtraCount() Global
    Return 0
EndFunction

String Function RegionName(Int number) Global
    If number == 1
        Return "Commonwealth"
    ElseIf number == 2
        Return "Far Harbor"
    ElseIf number == 3
        Return "Nuka-World"
    EndIf
    Return ""
EndFunction

; An extension must supply its own persistent stock heading in its own
; exterior world. Never send the player to a disabled, wrong or missing ref.
Bool Function RegionalLanding(Int refId, Int worldId, Int addon, Float dx, Float dy, Float dz, Float heading) Global
    If addon < 4
        Return false
    EndIf
    ObjectReference mark = Anchor(refId,0x34,addon)
    WorldSpace w = Lookup(worldId,addon) as WorldSpace
    If !mark || !w || mark.GetWorldSpace() != w
        Return false
    EndIf
    Return MovePlayer(refId,0x34,worldId,0,addon,true,dx,dy,dz,heading)
EndFunction

; F8 always uses exterior landings. It is independent of local door limits.
Bool Function Region(Int number, Float diameter) Global
    If !(diameter > 0.0)
        Return false
    EndIf
    If number == 1
        Return Jump(3, true, diameter)
    ElseIf number == 2
        Return Jump(10, true, diameter)
    ElseIf number == 3
        Return Jump(11, true, diameter)
    EndIf
    Return false
EndFunction

; Positive room numbers enter. Negative numbers exit. The 100 range crosses worlds.
; Keep the broad route query for existing scripts. Gameplay uses Contact,
; which resolves exactly one nearby door before checking its size limit.
Int Function Nearest(Float diameter) Global
    Return Candidate(diameter, false)
EndFunction

Int Function Candidate(Float diameter, Bool reportBlocked) Global
    Return FindRoute(diameter,reportBlocked,false)
EndFunction

Int Function Contact(Float diameter, Bool reportBlocked) Global
    If !(diameter > 0.0)
        Return 0
    EndIf
    Return FindRoute(diameter,reportBlocked,true)
EndFunction

Int Function FindRoute(Float diameter, Bool reportBlocked, Bool touching) Global
    Actor playerRef = Game.GetPlayer()
    If !playerRef
        Return 0
    EndIf
    Cell current = playerRef.GetParentCell()
    If !current || !current.IsAttached()
        Return 0
    EndIf
    If current.IsInterior()
        If current == (Lookup(0x800, 3) as Cell)
            Return 100
        EndIf
        If current == (Lookup(0x0A36EA, 0) as Cell)
            Return -1
        ElseIf current == (Lookup(0x05E62F, 0) as Cell)
            Return -2
        ElseIf current == (Lookup(0x0788D4, 0) as Cell)
            Return -3
        ElseIf current == (Lookup(0x03776D, 0) as Cell)
            Return -4
        ElseIf current == (Lookup(0x0E3CC4, 0) as Cell)
            Return -5
        ElseIf current == (Lookup(0x09C775, 0) as Cell)
            Return -6
        ElseIf current == (Lookup(0x095438, 0) as Cell)
            Return -7
        ElseIf current == (Lookup(0x001E64, 0) as Cell)
            Return -8
        ElseIf current == (Lookup(0x001E66, 0) as Cell)
            Return -9
        ElseIf current == (Lookup(0x02263E, 0) as Cell)
            Return -10
        ElseIf current == (Lookup(0x022683, 0) as Cell)
            Return -11
        ElseIf current == (Lookup(0x003392, 1) as Cell)
            Return -12
        ElseIf current == (Lookup(0x018595, 2) as Cell)
            Return -13
        ElseIf current == (Lookup(0x02A199, 0) as Cell)
            Return 100
        EndIf
        Return 0
    EndIf
    WorldSpace currentWorld = playerRef.GetWorldSpace()
    If !currentWorld
        Return 0
    EndIf
    ; From the city tier onward the mainland has no inbound destinations.
    ; Keep the interior, market and hub return branches available.
    If diameter >= 650.0 && currentWorld == (Lookup(0x3C, 0) as WorldSpace)
        Return 0
    EndIf
    Float x = playerRef.GetPositionX()
    Float y = playerRef.GetPositionY()
    Float z = playerRef.GetPositionZ()
    If touching
        Return AtEntrance(currentWorld,x,y,z,diameter,reportBlocked)
    EndIf
    Float dist = 0.0
    Float closest = 3240001.0
    Float closestLocked = 3240001.0
    Int best = 0
    Int oversize = 0
    Int fallback = 0
    If currentWorld == (Lookup(0x00003C, 0) as WorldSpace)
        If diameter < 9.0
            If z >= 7466.8374 && z <= 8026.8374
                dist = RangeSquared(x + 76283.4688, y - 93413.2812)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 0.80
                        If PairOpen(0x0A36EB, 0x01F65A, 0x0A3701, 0x01D2F9, 0)
                            best = 1
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x0A36EB, 0x01F65A, 0x0A3701, 0x01D2F9, 0)
                        oversize = 1
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
            If z >= 6627.9048 && z <= 7187.9048
                dist = RangeSquared(x + 69646.3672, y - 77664.3047)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.10
                        If PairOpen(0x08EB65, 0x01ED77, 0x05E844, 0x01ED77, 0)
                            best = 2
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x08EB65, 0x01ED77, 0x05E844, 0x01ED77, 0)
                        oversize = 2
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
            If z >= 5918.2725 && z <= 6478.2725
                dist = RangeSquared(x + 58080.7188, y - 73248.1641)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.15
                        If PairOpen(0x07895D, 0x1A665F, 0x0788F6, 0x1BED86, 0)
                            best = 3
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x07895D, 0x1A665F, 0x0788F6, 0x1BED86, 0)
                        oversize = 3
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
            If z >= 5903.1924 && z <= 6463.1924
                dist = RangeSquared(x + 60655.2266, y - 71363.5781)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.35
                        If PairOpen(0x04C3E0, 0x01F65A, 0x04C38B, 0x0787C5, 0)
                            best = 4
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x04C3E0, 0x01F65A, 0x04C38B, 0x0787C5, 0)
                        oversize = 4
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
            If z >= 5912.3760 && z <= 6472.3760
                dist = RangeSquared(x + 58199.0820, y - 75556.1484)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.60
                        If PairOpen(0x0E3DA1, 0x018C8B, 0x0E3D94, 0x018C8B, 0)
                            best = 5
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x0E3DA1, 0x018C8B, 0x0E3D94, 0x018C8B, 0)
                        oversize = 5
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
            If z >= 348.7773 && z <= 908.7773
                dist = RangeSquared(x - 11599.4951, y + 21001.6484)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.10
                        If PairOpen(0x19D1E3, 0x1A6662, 0x1AD6B3, 0x1BED86, 0)
                            best = 6
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x19D1E3, 0x1A6662, 0x1AD6B3, 0x1BED86, 0)
                        oversize = 6
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
            If z >= 592.0000 && z <= 1152.0000
                dist = RangeSquared(x - 16320.0010, y + 21664.0059)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.25
                        If PairOpen(0x095449, 0x1A6663, 0x095879, 0x1BED86, 0)
                            best = 7
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x095449, 0x1A6663, 0x095879, 0x1BED86, 0)
                        oversize = 7
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
        EndIf
        If RangeSquared(x + 14317.0, y + 28399.0) <= 12960000.0 && z >= 200.0 && z <= 3100.0
            If reportBlocked || Allowed(4, diameter)
                fallback = 104
            EndIf
        ElseIf RangeSquared(x - 20410.0, y + 11928.0) <= 3240000.0 && z >= 335.0 && z <= 895.0
            If reportBlocked || Allowed(5, diameter)
                fallback = 105
            EndIf
        EndIf
        If ((RangeSquared(x - 82346.4766, y - 120449.4922) <= 6760000.0 && z >= 13.7300 && z <= 1053.7300)) && Game.IsPluginInstalled("DLCCoast.esm")
            If reportBlocked || Allowed(10, diameter)
                fallback = 110
            EndIf
        EndIf
        If ((RangeSquared(x + 111604.2578, y - 20804.8730) <= 5760000.0 && z >= 6356.0000 && z <= 7356.0000) || (RangeSquared(x + 108387.8672, y - 23160.3281) <= 3610000.0 && z >= 6385.0630 && z <= 7385.0630)) && Game.IsPluginInstalled("DLCNukaWorld.esm")
            If reportBlocked || Allowed(11, diameter)
                fallback = 113
            EndIf
        EndIf
    ElseIf currentWorld == (Lookup(0x000F94, 0) as WorldSpace)
        If diameter < 9.0
            If z >= -1810.1223 && z <= -1250.1223
                dist = RangeSquared(x - 824.0113, y - 2440.7983)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.05
                        If PairOpen(0x001402, 0x000FFE, 0x001F63, 0x000FFE, 0)
                            best = 8
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x001402, 0x000FFE, 0x001F63, 0x000FFE, 0)
                        oversize = 8
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
            If z >= -1843.9062 && z <= -1283.9062
                dist = RangeSquared(x + 322.5362, y - 1939.2959)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.30
                        If PairOpen(0x001642, 0x000FFD, 0x001EDC, 0x022785, 0)
                            best = 9
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x001642, 0x000FFD, 0x001EDC, 0x022785, 0)
                        oversize = 9
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
        EndIf
        fallback = 100
    ElseIf currentWorld == (Lookup(0x054BD5, 0) as WorldSpace)
        If diameter < 9.0
            If z >= 369.6362 && z <= 929.6362
                dist = RangeSquared(x - 22410.0000, y + 11096.0000)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.45
                        If PairOpen(0x02296A, 0x11684E, 0x022661, 0x11684E, 0)
                            best = 10
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x02296A, 0x11684E, 0x022661, 0x11684E, 0)
                        oversize = 10
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
            If z >= 369.4750 && z <= 929.4750
                dist = RangeSquared(x - 21482.1387, y + 9464.7041)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.20
                        If PairOpen(0x022970, 0x01D931, 0x0226B9, 0x01D931, 0)
                            best = 11
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x022970, 0x01D931, 0x0226B9, 0x01D931, 0)
                        oversize = 11
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
        EndIf
        fallback = 100
    ElseIf currentWorld == (Lookup(0x000B0F, 1) as WorldSpace)
        If diameter < 9.0
            If z >= 520.0000 && z <= 1080.0000
                dist = RangeSquared(x - 55844.5820, y - 34841.8125)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.10
                        If PairOpen(0x0033B0, 0x1A6663, 0x003449, 0x1A6663, 1)
                            best = 12
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x0033B0, 0x1A6663, 0x003449, 0x1A6663, 1)
                        oversize = 12
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
        EndIf
        fallback = 100
    ElseIf currentWorld == (Lookup(0x00290F, 2) as WorldSpace)
        If diameter < 9.0
            If z >= 192.0000 && z <= 752.0000
                dist = RangeSquared(x + 356.1229, y + 15309.1494)
                If dist <= 3240000.0 && dist < closest
                    If diameter > 0.0 && diameter <= 1.10
                        If PairOpen(0x00C3D7, 0x077CFC, 0x018A06, 0x018C8C, 2)
                            best = 13
                            closest = dist
                        EndIf
                    ElseIf reportBlocked && dist < closestLocked && PairOpen(0x00C3D7, 0x077CFC, 0x018A06, 0x018C8C, 2)
                        oversize = 13
                        closestLocked = dist
                    EndIf
                EndIf
            EndIf
        EndIf
        fallback = 100
        If RangeSquared(x - 478.0, y + 18702.0) <= 3240000.0 && z >= 192.0 && z <= 752.0 && Allowed(12, diameter)
            fallback = 112
        EndIf
    ElseIf currentWorld == (Lookup(0x053C58, 2) as WorldSpace)
        fallback = 111
    EndIf
    ; A valid city entrance or outbound route takes priority over a small doorway.
    If best != 0
        Return best
    ElseIf fallback != 0
        Return fallback
    ElseIf reportBlocked
        Return oversize
    EndIf
    Return 0
EndFunction

; Match either the frame or its exterior teleport landing. At 70 units per
; metre the approach allowance covers the pilot, ball and a short reach.
; Close rooms never silently turn into an unrelated town exit.
Int Function AtEntrance(WorldSpace currentWorld, Float x, Float y, Float z, Float diameter, Bool reportBlocked) Global
    Float reach = 160.0 + 70.0 * diameter
    Float gate = 440.0
    If reach > gate
        gate = reach
        If gate > 1800.0
            gate = 1800.0
        EndIf
    EndIf
    If reach > 360.0
        reach = 360.0
    EndIf
    reach *= reach
    gate *= gate
    Float closest = 3240001.0
    Float dist = 0.0
    Int best = 0
    If currentWorld == (Lookup(0x00003C, 0) as WorldSpace)
        If diameter < 9.0
            If z >= 7576.8374 && z <= 7916.8374
                dist = RangeSquared(x + 76283.4688, y - 93413.2812)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 1
                EndIf
            EndIf
            If z >= 7587.2808 && z <= 7927.2808
                dist = RangeSquared(x + 76215.7578, y - 93517.3828)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 1
                EndIf
            EndIf
            If z >= 6737.9048 && z <= 7077.9048
                dist = RangeSquared(x + 69646.3672, y - 77664.3047)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 2
                EndIf
            EndIf
            If z >= 6814.0000 && z <= 7154.0000
                dist = RangeSquared(x + 69687.1172, y - 77290.0000)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 2
                EndIf
            EndIf
            If z >= 6028.2725 && z <= 6368.2725
                dist = RangeSquared(x + 58080.7188, y - 73248.1641)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 3
                EndIf
            EndIf
            If z >= 6024.5679 && z <= 6364.5679
                dist = RangeSquared(x + 58047.8789, y - 73284.0938)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 3
                EndIf
            EndIf
            If z >= 6013.1924 && z <= 6353.1924
                dist = RangeSquared(x + 60655.2266, y - 71363.5781)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 4
                EndIf
            EndIf
            If z >= 6012.5645 && z <= 6352.5645
                dist = RangeSquared(x + 60722.6758, y - 71447.3984)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 4
                EndIf
            EndIf
            If z >= 6022.3760 && z <= 6362.3760
                dist = RangeSquared(x + 58199.0820, y - 75556.1484)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 5
                EndIf
            EndIf
            If z >= 6024.5190 && z <= 6364.5190
                dist = RangeSquared(x + 58145.4375, y - 75563.6953)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 5
                EndIf
            EndIf
            If z >= 458.7773 && z <= 798.7773
                dist = RangeSquared(x - 11599.4951, y + 21001.6484)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 6
                EndIf
            EndIf
            If z >= 442.5302 && z <= 782.5302
                dist = RangeSquared(x - 11608.9775, y + 20957.6211)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 6
                EndIf
            EndIf
            If z >= 702.0000 && z <= 1042.0000
                dist = RangeSquared(x - 16320.0010, y + 21664.0059)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 7
                EndIf
            EndIf
            If z >= 700.9435 && z <= 1040.9435
                dist = RangeSquared(x - 16352.9590, y + 21669.2969)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 7
                EndIf
            EndIf
            If best == 1
                If (reportBlocked || diameter <= 0.80) && PairOpen(0x0A36EB, 0x01F65A, 0x0A3701, 0x01D2F9, 0)
                    Return 1
                EndIf
                Return 0
            ElseIf best == 2
                If (reportBlocked || diameter <= 1.10) && PairOpen(0x08EB65, 0x01ED77, 0x05E844, 0x01ED77, 0)
                    Return 2
                EndIf
                Return 0
            ElseIf best == 3
                If (reportBlocked || diameter <= 1.15) && PairOpen(0x07895D, 0x1A665F, 0x0788F6, 0x1BED86, 0)
                    Return 3
                EndIf
                Return 0
            ElseIf best == 4
                If (reportBlocked || diameter <= 1.35) && PairOpen(0x04C3E0, 0x01F65A, 0x04C38B, 0x0787C5, 0)
                    Return 4
                EndIf
                Return 0
            ElseIf best == 5
                If (reportBlocked || diameter <= 1.60) && PairOpen(0x0E3DA1, 0x018C8B, 0x0E3D94, 0x018C8B, 0)
                    Return 5
                EndIf
                Return 0
            ElseIf best == 6
                If (reportBlocked || diameter <= 1.10) && PairOpen(0x19D1E3, 0x1A6662, 0x1AD6B3, 0x1BED86, 0)
                    Return 6
                EndIf
                Return 0
            ElseIf best == 7
                If (reportBlocked || diameter <= 1.25) && PairOpen(0x095449, 0x1A6663, 0x095879, 0x1BED86, 0)
                    Return 7
                EndIf
                Return 0
            EndIf
        EndIf
        If (z >= 774.0000 && z <= 1914.0000 && RangeSquared(x + 15145.0674, y + 30057.5859) <= 577600.0) || (z >= 620.0000 && z <= 2680.0000 && RangeSquared(x + 14317.0000, y + 28399.0000) <= 577600.0) || (z >= 774.0000 && z <= 1914.0000 && RangeSquared(x + 15145.0674, y + 30057.5859) <= gate)
            Return 104
        ElseIf (z >= 335.0000 && z <= 895.0000 && RangeSquared(x - 20410.0000, y + 11928.0000) <= gate)
            Return 105
        EndIf
        If ((z >= 13.7300 && z <= 1053.7300 && RangeSquared(x - 82346.4766, y - 120449.4922) <= 705600.0) || (z >= 13.7300 && z <= 1053.7300 && RangeSquared(x - 82346.4766, y - 120449.4922) <= gate)) && Game.IsPluginInstalled("DLCCoast.esm")
            Return 110
        EndIf
        If ((z >= 6356.0000 && z <= 7356.0000 && RangeSquared(x + 111604.2578, y - 20804.8730) <= 705600.0) || (z >= 6356.0000 && z <= 7356.0000 && RangeSquared(x + 111604.2578, y - 20804.8730) <= gate) || (z >= 6385.0630 && z <= 7385.0630 && RangeSquared(x + 108387.8672, y - 23160.3281) <= 705600.0) || (z >= 6385.0630 && z <= 7385.0630 && RangeSquared(x + 108387.8672, y - 23160.3281) <= gate)) && Game.IsPluginInstalled("DLCNukaWorld.esm")
            Return 113
        EndIf
    ElseIf currentWorld == (Lookup(0x000F94, 0) as WorldSpace)
        If diameter < 9.0
            If z >= -1700.1223 && z <= -1360.1223
                dist = RangeSquared(x - 824.0113, y - 2440.7983)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 8
                EndIf
            EndIf
            If z >= -1700.1223 && z <= -1360.1223
                dist = RangeSquared(x - 878.2827, y - 2428.6533)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 8
                EndIf
            EndIf
            If z >= -1733.9062 && z <= -1393.9062
                dist = RangeSquared(x + 322.5362, y - 1939.2959)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 9
                EndIf
            EndIf
            If z >= -1741.1421 && z <= -1401.1421
                dist = RangeSquared(x + 281.6227, y - 1932.7145)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 9
                EndIf
            EndIf
            If best == 8
                If (reportBlocked || diameter <= 1.05) && PairOpen(0x001402, 0x000FFE, 0x001F63, 0x000FFE, 0)
                    Return 8
                EndIf
                Return 0
            ElseIf best == 9
                If (reportBlocked || diameter <= 1.30) && PairOpen(0x001642, 0x000FFD, 0x001EDC, 0x022785, 0)
                    Return 9
                EndIf
                Return 0
            EndIf
        EndIf
        If (z >= -1822.7493 && z <= -1262.7493 && RangeSquared(x - 1307.0994, y - 390.6129) <= gate)
            Return 100
        EndIf
    ElseIf currentWorld == (Lookup(0x054BD5, 0) as WorldSpace)
        If diameter < 9.0
            If z >= 479.6362 && z <= 819.6362
                dist = RangeSquared(x - 22410.0000, y + 11096.0000)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 10
                EndIf
            EndIf
            If z >= 490.7231 && z <= 830.7231
                dist = RangeSquared(x - 22462.7754, y + 11091.6816)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 10
                EndIf
            EndIf
            If z >= 479.4750 && z <= 819.4750
                dist = RangeSquared(x - 21482.1387, y + 9464.7041)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 11
                EndIf
            EndIf
            If z >= 480.9750 && z <= 820.9750
                dist = RangeSquared(x - 21473.2891, y + 9514.2539)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 11
                EndIf
            EndIf
            If best == 10
                If (reportBlocked || diameter <= 1.45) && PairOpen(0x02296A, 0x11684E, 0x022661, 0x11684E, 0)
                    Return 10
                EndIf
                Return 0
            ElseIf best == 11
                If (reportBlocked || diameter <= 1.20) && PairOpen(0x022970, 0x01D931, 0x0226B9, 0x01D931, 0)
                    Return 11
                EndIf
                Return 0
            EndIf
        EndIf
        If (z >= 332.0822 && z <= 892.0822 && RangeSquared(x - 20528.0098, y + 11923.2363) <= gate)
            Return 100
        EndIf
    ElseIf currentWorld == (Lookup(0x000B0F, 1) as WorldSpace)
        If diameter < 9.0
            If z >= 630.0000 && z <= 970.0000
                dist = RangeSquared(x - 55844.5820, y - 34841.8125)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 12
                EndIf
            EndIf
            If z >= 630.0000 && z <= 970.0000
                dist = RangeSquared(x - 55810.6406, y - 34807.8711)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 12
                EndIf
            EndIf
            If best == 12
                If (reportBlocked || diameter <= 1.10) && PairOpen(0x0033B0, 0x1A6663, 0x003449, 0x1A6663, 1)
                    Return 12
                EndIf
                Return 0
            EndIf
        EndIf
        If (z >= 519.8936 && z <= 1079.8936 && RangeSquared(x - 54405.6484, y - 33237.6445) <= gate)
            Return 100
        EndIf
    ElseIf currentWorld == (Lookup(0x00290F, 2) as WorldSpace)
        If diameter < 9.0
            If z >= 302.0000 && z <= 642.0000
                dist = RangeSquared(x + 356.1229, y + 15309.1494)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 13
                EndIf
            EndIf
            If z >= 302.5312 && z <= 642.5312
                dist = RangeSquared(x + 278.6142, y + 15308.9258)
                If dist <= reach && dist < closest
                    closest = dist
                    best = 13
                EndIf
            EndIf
            If best == 13
                If (reportBlocked || diameter <= 1.10) && PairOpen(0x00C3D7, 0x077CFC, 0x018A06, 0x018C8C, 2)
                    Return 13
                EndIf
                Return 0
            EndIf
        EndIf
        If diameter < 9.0 && ((z >= 262.0000 && z <= 682.0000 && RangeSquared(x - 478.0000, y + 18702.0000) <= 168100.0) || (z >= 262.0000 && z <= 682.0000 && RangeSquared(x - 2002.3896, y + 18717.9746) <= 168100.0))
            If reportBlocked || Allowed(12,diameter)
                Return 112
            EndIf
            Return 0
        EndIf
        If (z >= 205.0500 && z <= 765.0500 && RangeSquared(x - 588.3964, y + 22403.3750) <= gate)
            Return 100
        EndIf
    ElseIf currentWorld == (Lookup(0x53C58, 2) as WorldSpace)
        Return 111
    EndIf
    Return 0
EndFunction

String Function NameForRoute(Int number) Global
    If number == 1
        Return "Root Cellar  /  0.80 m"
    ElseIf number == -1
        Return "Exit Root Cellar"
    ElseIf number == 2
        Return "Mole Rat Den  /  1.10 m"
    ElseIf number == -2
        Return "Exit Mole Rat Den"
    ElseIf number == 3
        Return "Concord Speakeasy  /  1.15 m"
    ElseIf number == -3
        Return "Exit Concord Speakeasy"
    ElseIf number == 4
        Return "Concord Civic Access  /  1.35 m"
    ElseIf number == -4
        Return "Exit Concord Civic Access"
    ElseIf number == 5
        Return "Workhouse  /  1.60 m"
    ElseIf number == -5
        Return "Exit Workhouse"
    ElseIf number == 6
        Return "The Boylston Club  /  1.10 m"
    ElseIf number == -6
        Return "Exit The Boylston Club"
    ElseIf number == 7
        Return "Pearwood Residences  /  1.25 m"
    ElseIf number == -7
        Return "Exit Pearwood Residences"
    ElseIf number == 8
        Return "Schoolhouse  /  1.05 m"
    ElseIf number == -8
        Return "Exit Schoolhouse"
    ElseIf number == 9
        Return "Security Office  /  1.30 m"
    ElseIf number == -9
        Return "Exit Security Office"
    ElseIf number == 10
        Return "The Third Rail  /  1.45 m"
    ElseIf number == -10
        Return "Exit The Third Rail"
    ElseIf number == 11
        Return "Hotel Rexford  /  1.20 m"
    ElseIf number == -11
        Return "Exit Hotel Rexford"
    ElseIf number == 12
        Return "The Last Plank  /  1.10 m"
    ElseIf number == -12
        Return "Exit The Last Plank"
    ElseIf number == 13
        Return "Cappy's Cafe  /  1.10 m"
    ElseIf number == -13
        Return "Exit Cappy's Cafe"
    ElseIf number == 100
        Return "Exit to Starlight"
    ElseIf number == 104
        Return "Diamond City"
    ElseIf number == 105
        Return "Goodneighbor"
    ElseIf number == 110
        Return "Far Harbor"
    ElseIf number == 111
        Return "Exit to Nuka-Town USA"
    ElseIf number == 112
        Return "Nuka-Town Market  /  1.60 m"
    ElseIf number == 113
        Return "Nuka-Town USA"
    EndIf
    Return ""
EndFunction

String Function RouteLabel(Float diameter) Global
    Return NameForRoute(Nearest(diameter))
EndFunction

Bool Function Door(Int number, Float diameter) Global
    If number == 1
        If !(diameter > 0.0 && diameter <= 0.80)
            Debug.Notification("Too large for Root Cellar. Limit 0.80 m.")
            Return false
        EndIf
        If !PairOpen(0x0A36EB, 0x01F65A, 0x0A3701, 0x01D2F9, 0)
            Return false
        EndIf
        Return MovePlayer(0x0A3701, 0x01D2F9, 0x000000, 0x0A36EA, 0, false, -0.3784, -32.8352, 1.6370, 176.6543)
    ElseIf number == -1
        Return MovePlayer(0x0A36EB, 0x01F65A, 0x00003C, 0x000000, 0, true, 67.7110, 104.1016, 10.4434, 34.1769)
    ElseIf number == 2
        If !(diameter > 0.0 && diameter <= 1.10)
            Debug.Notification("Too large for Mole Rat Den. Limit 1.10 m.")
            Return false
        EndIf
        If !PairOpen(0x08EB65, 0x01ED77, 0x05E844, 0x01ED77, 0)
            Return false
        EndIf
        Return MovePlayer(0x05E844, 0x01ED77, 0x000000, 0x05E62F, 0, false, 119.5831, -632.6457, -0.4359, 154.7788)
    ElseIf number == -2
        Return MovePlayer(0x08EB65, 0x01ED77, 0x00003C, 0x000000, 0, true, -40.7500, -374.3047, 76.0952, 181.9133)
    ElseIf number == 3
        If !(diameter > 0.0 && diameter <= 1.15)
            Debug.Notification("Too large for Concord Speakeasy. Limit 1.15 m.")
            Return false
        EndIf
        If !PairOpen(0x07895D, 0x1A665F, 0x0788F6, 0x1BED86, 0)
            Return false
        EndIf
        Return MovePlayer(0x0788F6, 0x1BED86, 0x000000, 0x0788D4, 0, false, -29.5928, -45.2945, 0.0000, 219.9978)
    ElseIf number == -3
        Return MovePlayer(0x07895D, 0x1A665F, 0x00003C, 0x000000, 0, true, 32.8399, 35.9297, -3.7046, 42.3817)
    ElseIf number == 4
        If !(diameter > 0.0 && diameter <= 1.35)
            Debug.Notification("Too large for Concord Civic Access. Limit 1.35 m.")
            Return false
        EndIf
        If !PairOpen(0x04C3E0, 0x01F65A, 0x04C38B, 0x0787C5, 0)
            Return false
        EndIf
        Return MovePlayer(0x04C38B, 0x0787C5, 0x000000, 0x03776D, 0, false, 64.9668, -17.7581, -216.3657, 108.8620)
    ElseIf number == -4
        Return MovePlayer(0x04C3E0, 0x01F65A, 0x00003C, 0x000000, 0, true, -67.4492, 83.8203, -0.6279, 349.6868)
    ElseIf number == 5
        If !(diameter > 0.0 && diameter <= 1.60)
            Debug.Notification("Too large for Workhouse. Limit 1.60 m.")
            Return false
        EndIf
        If !PairOpen(0x0E3DA1, 0x018C8B, 0x0E3D94, 0x018C8B, 0)
            Return false
        EndIf
        Return MovePlayer(0x0E3D94, 0x018C8B, 0x000000, 0x0E3CC4, 0, false, -43.9408, -15.2857, 0.0000, 280.9777)
    ElseIf number == -5
        Return MovePlayer(0x247309, 0x34, 0x3C, 0, 0, true, 0.0, 0.0, 0.0, -1.0)
    ElseIf number == 6
        If !(diameter > 0.0 && diameter <= 1.10)
            Debug.Notification("Too large for The Boylston Club. Limit 1.10 m.")
            Return false
        EndIf
        If !PairOpen(0x19D1E3, 0x1A6662, 0x1AD6B3, 0x1BED86, 0)
            Return false
        EndIf
        Return MovePlayer(0x1AD6B3, 0x1BED86, 0x000000, 0x09C775, 0, false, 0.3320, 33.1578, -0.8705, 0.0000)
    ElseIf number == -6
        Return MovePlayer(0x19D1E3, 0x1A6662, 0x00003C, 0x000000, 0, true, 9.4824, 44.0273, -16.2471, 15.0000)
    ElseIf number == 7
        If !(diameter > 0.0 && diameter <= 1.25)
            Debug.Notification("Too large for Pearwood Residences. Limit 1.25 m.")
            Return false
        EndIf
        If !PairOpen(0x095449, 0x1A6663, 0x095879, 0x1BED86, 0)
            Return false
        EndIf
        Return MovePlayer(0x095879, 0x1BED86, 0x000000, 0x095438, 0, false, -59.9809, -0.6917, 0.0000, 268.2351)
    ElseIf number == -7
        Return MovePlayer(0x095449, 0x1A6663, 0x00003C, 0x000000, 0, true, 32.9580, -5.2910, -1.0565, 90.0002)
    ElseIf number == 8
        If !(diameter > 0.0 && diameter <= 1.05)
            Debug.Notification("Too large for Schoolhouse. Limit 1.05 m.")
            Return false
        EndIf
        If !PairOpen(0x001402, 0x000FFE, 0x001F63, 0x000FFE, 0)
            Return false
        EndIf
        Return MovePlayer(0x001F63, 0x000FFE, 0x000000, 0x001E64, 0, false, -47.7771, 12.7448, 0.0000, 190.3128)
    ElseIf number == -8
        Return MovePlayer(0x001402, 0x000FFE, 0x000F94, 0x000000, 0, true, 54.2714, -12.1450, 0.0000, 100.8406)
    ElseIf number == 9
        If !(diameter > 0.0 && diameter <= 1.30)
            Debug.Notification("Too large for Security Office. Limit 1.30 m.")
            Return false
        EndIf
        If !PairOpen(0x001642, 0x000FFD, 0x001EDC, 0x022785, 0)
            Return false
        EndIf
        Return MovePlayer(0x001EDC, 0x022785, 0x000000, 0x001E66, 0, false, -60.5039, 1.4900, 0.0000, 269.9998)
    ElseIf number == -9
        Return MovePlayer(0x001642, 0x000FFD, 0x000F94, 0x000000, 0, true, 40.9135, -6.5814, -7.2359, 100.6572)
    ElseIf number == 10
        If !(diameter > 0.0 && diameter <= 1.45)
            Debug.Notification("Too large for The Third Rail. Limit 1.45 m.")
            Return false
        EndIf
        If !PairOpen(0x02296A, 0x11684E, 0x022661, 0x11684E, 0)
            Return false
        EndIf
        Return MovePlayer(0x022661, 0x11684E, 0x000000, 0x02263E, 0, false, -48.2847, 14.3836, 0.0000, 272.7328)
    ElseIf number == -10
        Return MovePlayer(0x02296A, 0x11684E, 0x054BD5, 0x000000, 0, true, 52.7754, 4.3184, 11.0869, 90.7107)
    ElseIf number == 11
        If !(diameter > 0.0 && diameter <= 1.20)
            Debug.Notification("Too large for Hotel Rexford. Limit 1.20 m.")
            Return false
        EndIf
        If !PairOpen(0x022970, 0x01D931, 0x0226B9, 0x01D931, 0)
            Return false
        EndIf
        Return MovePlayer(0x0226B9, 0x01D931, 0x000000, 0x022683, 0, false, 0.8545, 57.2789, 0.0000, 359.0260)
    ElseIf number == -11
        Return MovePlayer(0x022970, 0x01D931, 0x054BD5, 0x000000, 0, true, -8.8496, -49.5498, 1.5000, 179.5191)
    ElseIf number == 12
        If !(diameter > 0.0 && diameter <= 1.10)
            Debug.Notification("Too large for The Last Plank. Limit 1.10 m.")
            Return false
        EndIf
        If !PairOpen(0x0033B0, 0x1A6663, 0x003449, 0x1A6663, 1)
            Return false
        EndIf
        Return MovePlayer(0x003449, 0x1A6663, 0x000000, 0x003392, 1, false, 35.2443, 23.4488, 0.0000, 45.0001)
    ElseIf number == -12
        Return MovePlayer(0x0033B0, 0x1A6663, 0x000B0F, 0x000000, 1, true, -33.9414, -33.9414, 0.0000, 224.9997)
    ElseIf number == 13
        If !(diameter > 0.0 && diameter <= 1.10)
            Debug.Notification("Too large for Cappy's Cafe. Limit 1.10 m.")
            Return false
        EndIf
        If !PairOpen(0x00C3D7, 0x077CFC, 0x018A06, 0x018C8C, 2)
            Return false
        EndIf
        Return MovePlayer(0x018A06, 0x018C8C, 0x000000, 0x018595, 2, false, 48.7906, 45.3219, 5.3562, 46.5929)
    ElseIf number == -13
        Return MovePlayer(0x00C3D7, 0x077CFC, 0x00290F, 0x000000, 2, true, 77.5087, 0.2236, 0.5312, 90.0002)
    EndIf
    Return false
EndFunction

Bool Function Route(Float diameter) Global
    ; A direct request still reports blocked doors and size limits.
    Return RouteChoice(0, diameter)
EndFunction

Bool Function FollowRoute(Int expected, Float diameter) Global
    ; The caller must have selected a destination before preparing the move.
    If expected == 0
        Return false
    EndIf
    Return RouteChoice(expected, diameter)
EndFunction

Bool Function FollowContact(Int expected, Float diameter) Global
    If expected == 0 || Contact(diameter,false) != expected
        Return false
    EndIf
    Return UseRoute(expected,diameter)
EndFunction

Bool Function RouteChoice(Int expected, Float diameter) Global
    ; Recheck eligibility after preparation. Never substitute a different door
    ; or the town exit for the route the player selected.
    Int number = Candidate(diameter, expected == 0)
    If expected != 0 && number != expected
        Return false
    EndIf
    Return UseRoute(number,diameter)
EndFunction

Bool Function UseRoute(Int number, Float diameter) Global
    If number == 0
        If diameter >= 650.0
            Debug.Notification("Entrances closed at 650 m. Hold F7 to escape.")
        ElseIf diameter >= 9.0
            Debug.Notification("Town entrances only. Hold F7 to escape.")
        Else
            Debug.Notification("No nearby route.")
        EndIf
        Return false
    ElseIf number == 100
        Return Escape()
    ElseIf number == 111
        ; Leave by the east door while there is room in the lane. Keep the
        ; town gate for bigger balls or a missing roadside marker.
        If diameter > 0.0 && diameter < 3.50
            If MovePlayer(0x049116, 0x34, 0x00290F, 0x000000, 2, true, -1546.0069, -154.5996, -1.9815, 110.0)
                Return true
            EndIf
        EndIf
        If Jump(11, true, diameter)
            Return true
        EndIf
        Return Escape()
    ElseIf number == 113
        Return Jump(11, false, diameter)
    ElseIf number > 100
        Return Jump(number - 100, false, diameter)
    ElseIf number < 0
        If Door(number, diameter)
            Return true
        EndIf
        ; The exterior may have disappeared or been displaced after entry.
        Return Escape()
    EndIf
    Return Door(number, diameter)
EndFunction
