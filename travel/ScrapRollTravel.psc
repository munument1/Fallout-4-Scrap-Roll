Scriptname ScrapRollTravel Hidden

; One explicit selection, one player MoveTo. No quest, alias, map or inventory writes.
Function Warp(Int destination, Float offsetX, Float offsetY, Float offsetZ, Bool leaving, Float facing) Global
    Actor playerRef = Game.GetPlayer()
    ObjectReference target = Game.GetForm(destination) as ObjectReference
    If !playerRef || !target || target.IsDeleted() || target.IsDisabled()
        Return
    EndIf
    If playerRef.IsDead() || playerRef.IsBleedingOut() || playerRef.IsUnconscious() || playerRef.GetSitState() != 0
        Return
    EndIf
    If playerRef.IsInScene() || !Game.IsMovementControlsEnabled() || Game.IsVATSPlaybackActive()
        Return
    EndIf
    ; Do not strand a player who enters combat in a room.
    If !leaving && playerRef.IsInCombat()
        Return
    EndIf
    playerRef.MoveTo(target, offsetX, offsetY, offsetZ, true)
    If facing >= 0.0
        playerRef.SetAngle(0.0, 0.0, facing)
    EndIf
EndFunction
