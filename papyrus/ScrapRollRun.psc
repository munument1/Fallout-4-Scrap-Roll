Scriptname ScrapRollRun extends Quest
; Scrap Roll uses a dedicated character. New Game leaves the prologue after the mirror.
; The moving mesh, its children and the pickup course are all temporary references.
; A player's inventory is touched for real junk only after explicitly choosing Scavenge.

Actor pilot
ObjectReference orb
ScrapRollDrive drive
Float[] pathSample
Float[] socketsX
Float[] socketsY
Float[] socketsZ
Float[] stockX
Float[] stockY
Float[] stockZ
Float[] pivots
Float[] limits
Float[] tips
Float[] tipsB
Int[] mounts
Int[] mountsB
Int[] highlights
Float[] sizeOnPin
Float[] firstReach
Float[] lever
Float[] radOffset
Float currentRise
Float peakRise
Float maxDrift
Float lagAngle
Float rollRate
Float sideSpeed
Float spinY
Float spinZ
ObjectReference beacon
InputEnableLayer controls
FormList models
FormList displayEffects
Form pinCarrier
ObjectReference pivotRoot
ObjectReference originLock
ObjectReference skinLayer
Float pivotRadius
VisualEffect[] propEffects
VisualEffect[] heldEffects
Int activeEffects
Int fxPlaced
Int fxFailed
FormList safeList
Form helmet
ObjectReference hatStand
Bool hatOffered
Bool hatTaken
Bool hatPrompt
Bool takingHat
Bool steeringActive
Bool wheelControl
Int inputCount
Int[] pedalDown
Int[] pedalUp
Float[] pedalSpan
Float pedalStart
Float[] keyReleasedAt
Int discardedReleases
Float[] steering
Form[] clothes
Perk veil
MusicType track
ActorValue speedAV
Bool booted
Bool changed
Bool audioOn = true
Bool outfitOn = true
Bool playingTrack
Bool woreHelmet
Bool gaveHelmet
Bool initialGhost
Bool initialPerk
Bool firstView
Float oldScale
Float oldJump
Float addedSpeed
Float cameraSize
Bool narrowStreet
Bool vaultSeen
Bool pathReady
Int openingStep
Bool busy
Bool confirmExit
Int choiceSerial
Int pendingChoice
Int choiceRetries
Bool returningToMenu
Bool abort
Bool timed
Bool live
Bool yard
Bool indoor
Bool won
Bool rendering
Bool cityQueued
Bool emergency
Bool quick
Bool refreshing
Bool hudLoading
String overlayPath = ""
String info = ""
String pickup = ""
Bool lastWasLot
String site = ""
String lastInfo = ""
Float infoTo
Float noteNext
Float lastHUD
Int noteCount
Int phase = 0
Int generation = 0
Int key
Int choice
Int place
Int mapLevel
Int mapEntry
Int visitedMap
Int courseRegion = 1
Int activeBoard
Int[] boardGoals
Int[] boardTaken
Int boardProgress
Int boardGoal
Int lotBase
Int[] activeFirst
Int[] activeLast
Int[] islandCity
Int[] islandLand
Int[] parkCity
Int[] parkLand
Int[] inboxBoards
Int processingBoard
Int guideLot
Float guideX
Float guideY
Float guideDistance
Int guidePass
Int guideCursor
Int growthTrips
Int regionVisits
Int initial
Int grade
Int style
Int clock
Int collected
Int personal
Int[] records
Float elapsed
Float stamp
Float screenSince = -1.0
Bool revealRequested
Int viewRestores
Float startedAt
Float initialM
Float volume
Float diameter
Float progress
Float radius
Float rx
Float ry
Float rz
Float px
Float py
Float pz
Float yaw
Float stepX
Float stepY
Float pitch
Float movement
Float floorZ
Float focusHeight
Int motionTicks
Int fieldTicks
Cell activeCell
WorldSpace activeWorld

Float[] gates
Float[] gains
String[] ranks
Int[] boundaries
Int[] tags
Int[] tagsB
Int[] levels
Int[] levelsB
Float[] slender
Float[] slenderB
Float[] lift
Float[] liftB
Float[] span
Float[] spanB
Float[] scales
Float[] scalesB
ObjectReference[] pieces
Int[] kept
Int[] age
Int[] burial
Int reduced
Int cancelledMounts
Float[] original
Int shellCount
Int sunk
Int lost
Int updates
Int scans
Int earned
Int wrong
Int scheduled
Int blockSlot
Int previousGrade
ObjectReference[] props
Int[] objects
Float[] fx
Float[] fy
Float[] fz
Float[] reach
Int courseCount
Int nextSpawn
Int nextPick
Int nextRetire
Int nextClear
Int nextIn
Int nextOut
Int[] inbox
Int[] credit
; A yard lot earns a catalogue bonus, but has its own title and its own
; collisionless pin. Keep these aligned with both the ring and the shell.
Form[] inboxPins
String[] inboxTitles
Form processingPin
Form[] shellPins
; An actor uses its own live receipt. IDs 0..255 are course records and
; 256..383 belong to the local art library. No race or outfit lookup table.
FormList actorTypes
FormList actorCatalog
FormList actorWorlds
FormList actorCells
Int actorArea
Int actorAreaLoads
Int actorAreaCount
FormList actorTemplates
FormList actorLedger
FormList actorDiscoveries
FormList looseLedger
FormList streetBases
Int streetTaken
Int vehiclesTaken
Int borrowedLoose
ActorValue concealment
Bool workActors
Int actorBridge
Int[] actorGrades
Float[] actorSizes
Float[] actorScales
Actor[] actorSources
Actor[] actorBodies
; Only references created by DisplayBody may be disabled or deleted.
Actor[] actorStandins
Float[] actorFirstSize
Int actorRejoins
Int actorRetries
Int bodyTest
Float lastNeed
Float lastScale
Int lastRace
Int traceHead
Int traceStart
Int traceEnd
Float[] tracePosX
Float[] tracePosY
Float[] tracePosZ
Float[] traceWidth
Float[] traceSize
Float[] traceFootX
Float[] traceFootY
Float[] traceFootZ
Int footContacts
Int sweptLoose
Int deniedSight
Int pastContact
Int streetQueries
Int missedSize
Int failedBorrow
Float[] tracePosW
Float[] tracePosI
Float[] tracePosJ
Float[] tracePosK
String[] actorNames
Int actorHits
Int actorMounts
Int actorScans
Int actorCandidates
Int actorMisses
Int actorReleases
Int actorSeen
Int actorLast
String actorTitle
Int actorFront
Int actorBack
Int[] actorQueue
Int actorNext
ActorBase[] actorBases
Bool[] actorLoose
Bool[] actorCrouch
Bool[] actorWeapon
Float[] bodyYaw
Float[] bodyX
Float[] bodyY
Float[] bodyZ
Float[] poseW
Float[] poseX
Float[] poseY
Float[] poseZ
Float[] normalU
Float[] normalV
Float[] normalH
Float[] bodyRise
Int actorBound
Int actorCopies
Int actorStep
Int actorQuery
Int actorFallback
Int actorLive
Bool actorHidden
Int[] actorReport
FormList nativeLots
Form[] yardLod
Int[] lotResults
Float[] lotRanges
Int[] lotKeys
Int detailSwitches
Int yardOffset
; 2 x 4096 possible indices, in 16-bit words under the VM's array limit.
Int[] cityFirst
Int[] cityLast
Int[] reliefFirst
Int[] reliefLast
Int[] lotMasks
Int processingAt
Int earlyCredits
Int resultCredits
Int acceptedHits
Int ignoredCities
Float[] fieldScale
Float trackX
Float trackY
Float trackZ
Float trackDirX
Float trackDirY
Float trackDistance
Float endX
Float endY
Float hudWait
Float keyTime
Float lastMove
Float lastService
Int escapeRun
Int releasedKeys
Bool audioBusy
Bool outfitBusy
Bool finishQueued
Bool workMotion
Bool workProps
Bool workAttach
Bool workLoot
Bool workScan
Bool workHUD
Bool workView
Bool workScene

Event OnInit()
    Boot()
EndEvent

Event OnQuestInit()
    Boot()
EndEvent

Function Boot()
    If booted
        Return
    EndIf
    booted = true
    pilot = Game.GetPlayer()
    models = LocalForm(0x861) as FormList
    displayEffects = LocalForm(0x862) as FormList
    pinCarrier = LocalForm(0x824)
    actorTypes = LocalForm(0x863) as FormList
    actorLedger = LocalForm(0x864) as FormList
    actorDiscoveries = LocalForm(0x865) as FormList
    looseLedger = LocalForm(0x866) as FormList
    streetBases = LocalForm(0x867) as FormList
    concealment = Game.GetForm(0x2F3) as ActorValue
    If actorTypes && actorLedger && actorDiscoveries
        actorBridge = 1
        If Game.IsPluginInstalled("DLCCoast.esm")
            Form coastLife = Game.GetFormFromFile(0x57760,"DLCCoast.esm")
            If coastLife && !actorTypes.HasForm(coastLife)
                actorTypes.AddForm(coastLife)
            EndIf
        EndIf
    EndIf
    safeList = LocalForm(0x860) as FormList
    helmet = LocalForm(0x1100)
    veil = LocalForm(0x1000) as Perk
    speedAV = Game.GetForm(0x2da) as ActorValue
    track = LocalForm(0x850) as MusicType
    DisableSteering()
    gates = ScrapRollData.Diameters()
    records = new Int[gates.Length]
    gains = ScrapRollData.Scores()
    ranks = ScrapRollData.Names()
    boundaries = ScrapRollData.Start()
    tags = ScrapRollData.Tags()
    tagsB = ScrapRollData.TagsB()
    levels = ScrapRollData.Tiers()
    levelsB = ScrapRollData.TiersB()
    slender = ScrapRollData.Slender()
    slenderB = ScrapRollData.SlenderB()
    lift = ScrapRollData.Floors()
    liftB = ScrapRollData.FloorsB()
    span = ScrapRollData.Spans()
    spanB = ScrapRollData.SpansB()
    scales = ScrapRollData.Sizes()
    scalesB = ScrapRollData.SizesB()
    socketsX = ScrapRollData.SocketX()
    socketsY = ScrapRollData.SocketY()
    socketsZ = ScrapRollData.SocketZ()
    stockX = ScrapRollData.SocketX()
    stockY = ScrapRollData.SocketY()
    stockZ = ScrapRollData.SocketZ()
    mounts = ScrapRollData.Mounts()
    mountsB = ScrapRollData.MountsB()
    tips = ScrapRollData.Tips()
    tipsB = ScrapRollData.TipsB()
    highlights = ScrapRollData.Highlights()
    pivots = ScrapRollData.Pivot()
    limits = ScrapRollData.Limits()
    RegisterForRemoteEvent(pilot, "OnPlayerLoadGame")
    Bind()
    StartTimer(1.3,1)
EndFunction

Function Bind()
    RegisterForKey(117)
    RegisterForKey(118)
    RegisterForKey(119)
    RegisterForKey(114)
    RegisterForKey(115)
    RegisterForKey(69)
    RegisterForKey(13)
    RegisterForKey(32)
    RegisterForKey(87)
    RegisterForKey(83)
    RegisterForKey(65)
    RegisterForKey(68)
EndFunction

Form Function LocalForm(Int fid)
    Return Game.GetFormFromFile(fid,"ScrapRoll.esp")
EndFunction

Event Actor.OnPlayerLoadGame(Actor akSender)
    returningToMenu = false
    pendingChoice = 0
    confirmExit = false
    overlayPath = ""
    hudLoading = false
    Bind()
    If changed || phase != 0
        abort = true
        generation += 1
        phase = 10
        Utility.Wait(0.5)
        StopAll()
    Else
        StartTimer(1.0,1)
    EndIf
EndEvent

Event OnQuestShutdown()
    shuttingDown = true
    CancelTimer(1)
    StopAll()
EndEvent

Event OnTimer(Int id)
    If id >= 5000
        CheckChoice(id)
    ElseIf id == 1
        WatchStart()
    ElseIf id == 2 && phase == 1
        Contact()
    ElseIf id == 4 && phase == 6
        Populate(generation)
    ElseIf id == 5 && phase == 6
        ScanField(generation)
    ElseIf id == 6 && phase == 6
        Collect(generation)
    ElseIf id == 7 && phase == 6
        Surface(generation)
    ElseIf id == 8 && phase == 6
        Scoreboard(generation)
    ElseIf id == 9 && phase == 6
        Supervise(generation)
    ElseIf id == 10 && phase == 6 && !yard && mapLevel == 0
        Salvage(generation)
    ElseIf id == 13 && phase == 6 && actorBridge > 0 && mapLevel == 0 && !workActors
        SearchActors(generation)
    ElseIf id == 12 && phase == 6
        UpdateClock(generation)
    EndIf
EndEvent

Event OnKeyDown(Int code)
    If returningToMenu || confirmExit
        Return
    EndIf
    If phase == 6 && !busy && steeringActive && SteerKey(code,true)
        Return
    EndIf
    ; Arm a long hold only in an active run. Do this before any yielding
    ; function call. A short release can recenter independently of this flag.
    If code == 118
        Int ticket = releasedKeys
        emergency = true
        escapeRun = generation
        ; Papyrus can suspend between assignments and run the release first.
        ; A press that overlaps its own release must not leave the key armed.
        If phase != 6 || busy || abort || workView || ticket != releasedKeys
            emergency = false
        EndIf
        Return
    EndIf
    key = code
    keyHits += 1
    If code == 117
        If phase == 0 && (openingStep == 0 || openingStep == 5)
            Summon(false)
        ElseIf (phase == 6 || phase == 7) && !busy
            AskToLeave()
        EndIf
    ElseIf (code == 69 || code == 13) && openingStep == 4 && phase == 0 && hatStand && !busy
        TakePartyHat()
    ElseIf (code == 69 || code == 13) && phase == 1 && beacon && !busy && !Utility.IsInMenuMode() && pilot.GetDistance(beacon) <= 245.0
        Menu()
    ElseIf code == 13 && phase == 7 && !busy
        Restart()
    ElseIf phase == 6 && !busy
        If code == 32 && drive && pathSample
            ; The mover responds only to a measured rise after a jump request.
            pathSample[25] = floorZ
            pathSample[24] = 1.60
            If steeringActive
                steering[12] = 1.0
            EndIf
        ElseIf code == 119
            RegionMenu()
        ElseIf code == 69
            ; Keep vanilla activation suppressed. E selects only the supported
            ; entrance at the ball, never a conversation or a quest trigger.
            If !abort && !closing && !workView && !finishQueued && !Utility.IsInMenuMode()
                Transit(false)
            EndIf
        ElseIf code == 114
            audioOn = !audioOn
            Music(audioOn)
            If audioOn
                Hint("Music on")
            Else
                Hint("Music off")
            EndIf
        ElseIf code == 115
            If !outfitBusy
                outfitOn = !outfitOn
                Costume(outfitOn)
                If outfitOn
                    Hint("Party hat on")
                Else
                    Hint("Party hat off")
                EndIf
            EndIf
        ElseIf code == 13 && !timed
            Finish()
        EndIf
    EndIf
EndEvent

Event OnKeyUp(Int code, Float held)
    If steeringActive && SteerKey(code,false,held)
        steering[26] = held
        Return
    EndIf
    If code != 118
        Return
    EndIf
    Bool armed = emergency && escapeRun == generation
    releasedKeys += 1
    emergency = false
    If phase != 6 || busy || abort || closing || held < 0.0
        Return
    EndIf
    If held >= 1.0 && (!armed || workView)
        Return
    EndIf
    ; A release supplies the actual duration. A lost release or a stale
    ; timer can never transfer the pilot. A repeated long release is inert.
    key = code
    keyTime = held
    keyHits += 1
    If held >= 1.0
        Transit(true,true)
    Else
        RecenterView()
    EndIf
EndEvent

Bool Function CanBegin()
    readiness = 1
    If !pilot || !pilot.Is3DLoaded() || !Game.IsMovementControlsEnabled() || Utility.IsInMenuMode()
        Return false
    EndIf
    readiness = 2
    If pilot.IsDead() || pilot.IsInScene() || pilot.IsInPowerArmor() || pilot.GetSitState() != 0 || Game.IsVATSPlaybackActive()
        Return false
    EndIf
    readiness = 3
    Return true
EndFunction

Bool Function Installed()
    Return models && safeList && veil && track && models.GetSize() == (tags.Length + tagsB.Length) && Game.IsPluginInstalled("ScrapRoll.esp")
EndFunction

; Only the vanilla mirror in the prewar world may start a new session.
; Editing a face, changing sex, and dismissing the confirmation do not count.
Bool Function MirrorReady(Quest intro, Quest tutorial)
    Return intro && tutorial && intro.IsRunning() && intro.IsStageDone(15) && !intro.IsStageDone(30) && tutorial.IsStageDone(2025) && !UI.IsMenuOpen("LooksMenu") && pilot.GetSitState() == 0 && Game.IsMovementControlsEnabled()
EndFunction

ObjectReference Function VaultObject(Int refId, Int baseId)
    ObjectReference obj = Game.GetForm(refId) as ObjectReference
    If obj && !obj.IsDeleted() && obj.GetBaseObject() == Game.GetForm(baseId)
        Return obj
    EndIf
    Return None
EndFunction

Bool Function ParkVaultGroup(Int refId, Int baseId)
    ObjectReference marker = VaultObject(refId,baseId)
    If !marker
        Return false
    EndIf
    If !marker.IsDisabled()
        marker.Disable(false)
    EndIf
    Return marker.IsDisabled()
EndFunction

Bool Function OpenVaultDoor(Int refId, Int baseId)
    ObjectReference entry = VaultObject(refId,baseId)
    If !entry || entry.GetParentCell() != Game.GetForm(0x16D8) || !entry.Is3DLoaded()
        Return false
    EndIf
    entry.BlockActivation(false,false)
    If entry.IsLocked()
        entry.Lock(false,false)
    EndIf
    If entry.GetOpenState() != 1 && entry.GetOpenState() != 2
        entry.SetOpen(true)
    EndIf
    Return !entry.IsLocked() && !entry.IsActivationBlocked()
EndFunction

Bool Function ClearVaultPath()
    ; All fourteen postwar radroach references share this enable parent.
    ; The cryolator case, the Pip-Boy, the main gear door and lift stay vanilla.
    Bool clear = ParkVaultGroup(0xA77B4,0xE4610)
    Bool barrier = ParkVaultGroup(0xA6C09,0x3B)
    Bool passage = OpenVaultDoor(0xA6C08,0x4D9C1)
    Bool office = OpenVaultDoor(0xA1693,0x244EE)
    Return clear && barrier && passage && office
EndFunction

Function WakeInVault(MQ101QuestScript intro)
    If busy || phase != 0 || vaultSeen || returningToMenu || openingStep != 1
        Return
    EndIf
    busy = true
    openingStep = 2
    If !Installed() || !VaultObject(0x4A011,0x2522D)
        Debug.MessageBox("Scrap Roll could not load Vault 111. Check the dedicated profile and choose New Game.")
        Utility.Wait(0.4)
        LeaveForMenu()
        Return
    EndIf
    ; Keep the character the player just confirmed. Let the game's own
    ; postwar pod and awakening scenes place and release the player.
    InputEnableLayer layer = intro.MQ101EnableLayer
    If layer
        layer.Reset()
        intro.MQ101EnableLayer = None
    EndIf
    InputEnableLayer transfer = InputEnableLayer.Create()
    If transfer
        transfer.EnableMovement(false)
        transfer.EnableCamSwitch(false)
        transfer.EnableActivate(false)
    EndIf
    Game.ForceFirstPerson()
    Game.SetCharGenHUDMode(0)
    Game.ForceDisableSSRGodraysDirLight(false,false,false)
    pilot.SetHasCharGenSkeleton(false)
    pilot.ChangeAnimArchetype(Game.GetForm(0x6B508) as Keyword)
    Weather.EnableAmbientParticles(true)
    ParkVaultGroup(0xA77B4,0xE4610)
    Debug.Notification("Scrap Roll     Waking up in Vault 111")
    Game.FadeOutGame(true,true,0.0,0.60,false)
    Utility.Wait(0.65)
    ; 780 opens the transfer doors. 810 preloads the postwar vault and
    ; enters 900. Never complete the Pip-Boy, door or elevator for the player.
    intro.SetStage(780)
    openingStep = 3
    intro.SetStage(810)
    If transfer
        transfer.Reset()
        transfer.Delete()
    EndIf
    openingStep = 4
    busy = false
EndFunction

Bool Function CanWearVaultHat()
    ; The gate announcement can keep the pilot in a scene while the player
    ; walks freely. Equipping this one optional item never advances the quest.
    If !pilot || openingStep != 4 || phase != 0 || busy || !hatStand || !helmet || hatTaken || takingHat
        Return false
    EndIf
    If pilot.GetParentCell() != Game.GetForm(0x16D8) || !pilot.Is3DLoaded() || pilot.GetDistance(hatStand) > 225.0
        Return false
    EndIf
    If !Game.IsMovementControlsEnabled() || Utility.IsInMenuMode() || Game.IsVATSPlaybackActive()
        Return false
    EndIf
    Return !pilot.IsDead() && !pilot.IsInPowerArmor() && pilot.GetSitState() == 0
EndFunction

Function OfferPartyHat()
    If !helmet || hatTaken || takingHat || !pilot || pilot.GetParentCell() != Game.GetForm(0x16D8)
        Return
    EndIf
    If !hatStand
        Form display = LocalForm(0x826)
        If !display
            Return
        EndIf
        ObjectReference prop = pilot.PlaceAtMe(display,1,false,true,true)
        If !prop
            Return
        EndIf
        ; Left of the gate, clear of the lift trigger and the descending steps.
        prop.SetPosition(-5054.0,-338.0,-135.0)
        prop.SetAngle(0.0,0.0,67.0)
        prop.EnableNoWait(false)
        hatStand = prop
        hatOffered = true
        outfitOn = pilot.IsEquipped(helmet)
    EndIf
    If !hatPrompt && CanWearVaultHat()
        hatPrompt = true
        Debug.Notification("E    Take and wear the Scrap Roll Party Hat")
    EndIf
EndFunction

Function TakePartyHat()
    If !CanWearVaultHat() || takingHat || hatTaken || !hatStand
        Return
    EndIf
    takingHat = true
    If pilot.GetItemCount(helmet) == 0
        pilot.AddItem(helmet,1,true)
    EndIf
    pilot.EquipItem(helmet,false,true)
    Int wait = 0
    While wait < 12 && !pilot.IsEquipped(helmet)
        Utility.Wait(0.08)
        wait += 1
    EndWhile
    If pilot.IsEquipped(helmet)
        hatTaken = true
        outfitOn = true
        Destroy(hatStand)
        hatStand = None
        Debug.Notification("Party hat equipped.    F4   Toggle while rolling")
    Else
        hatPrompt = false
    EndIf
    takingHat = false
EndFunction

Function WatchStart()
    If phase != 0 || vaultSeen || returningToMenu
        Return
    EndIf
    Float retry = 1.4
    If pilot && openingStep <= 1 && pilot.GetWorldSpace() == Game.GetForm(0xA7FF4)
        openingStep = 1
        retry = 0.35
        MQ101QuestScript intro = Game.GetForm(0x1ED86) as MQ101QuestScript
        Quest tutorial = Game.GetForm(0x160147) as Quest
        If MirrorReady(intro,tutorial)
            WakeInVault(intro)
        EndIf
    ElseIf pilot && openingStep == 4 && pilot.GetParentCell() == Game.GetForm(0x16D8)
        Quest awake = Game.GetForm(0x1CC2A) as Quest
        retry = 0.55
        ; Stage 6 is the Pip-Boy boot. The door can only be open after that.
        If awake && awake.IsStageDone(8) && !awake.IsStageDone(10) && !hatTaken
            OfferPartyHat()
        EndIf
        If awake && awake.IsStageDone(0) && !awake.IsStageDone(6)
            If !pathReady
                pathReady = ClearVaultPath()
            EndIf
        EndIf
    ElseIf pilot && pilot.GetWorldSpace() == Game.GetForm(0x3C)
        Quest departure = Game.GetForm(0x1CC2A) as Quest
        Float x = pilot.GetPositionX() + 88690.0
        Float y = pilot.GetPositionY() - 90487.0
        Float z = pilot.GetPositionZ()
        If x*x + y*y < 518400.0 && z > 8840 && z < 9150 && CanBegin()
            ; Stage 5 unlocks the surface controls. The elevator scene can
            ; briefly reclaim input between CanBegin and Summon.
            If openingStep == 0 || (openingStep == 4 && departure && departure.IsStageDone(6) && departure.IsStageDone(10))
                openingStep = 5
                Destroy(hatStand)
                hatStand = None
                If hatOffered && helmet
                    outfitOn = pilot.IsEquipped(helmet)
                EndIf
            EndIf
            If openingStep == 5 && !vaultSeen
                Summon(true)
            EndIf
        EndIf
    EndIf
    If phase == 0 && !vaultSeen && !returningToMenu
        StartTimer(retry,1)
    EndIf
EndFunction

Function Summon(Bool vault)
    If phase != 0 || busy
        Return
    EndIf
    busy = true
    If !CanBegin()
        If !vault
            Debug.Notification("Stand outside power armor with movement controls active.")
        EndIf
        busy = false
        Return
    EndIf
    If !Installed()
        Debug.Notification("Scrap Roll installation incomplete. Check the enabled plugins.")
        busy = false
        Return
    EndIf
    Float angle = pilot.GetAngleZ()
    Float x = pilot.GetPositionX() + 155*Math.Sin(angle)
    Float y = pilot.GetPositionY() + 155*Math.Cos(angle)
    Float z = pilot.GetPositionZ() + 36.0
    If vault
        x = -88518.0
        y = 90385.0
        z = 9030.0
    EndIf
    beacon = pilot.PlaceAtMe(LocalForm(0x810),1,false,true,true)
    If !beacon
        busy = false
        Return
    EndIf
    beacon.SetScale(2.20)
    beacon.SetPosition(x,y,z)
    beacon.SetAngle(0,0,angle)
    beacon.EnableNoWait(false)
    If vault
        vaultSeen = true
    EndIf
    phase = 1
    abort = false
    busy = false
    startedAt = Utility.GetCurrentRealTime()
    LoadDisplay()
    Debug.Notification("Scrap Roll    Press E or Enter by the orange ball.")
    StartTimer(0.25,2)
EndFunction

Function Contact()
    If phase != 1 || busy
        Return
    EndIf
    If !beacon || !beacon.Is3DLoaded()
        If Utility.GetCurrentRealTime() - startedAt > 8
            StopAll()
            Return
        EndIf
    Else
        Float dist = pilot.GetDistance(beacon)
        If dist > 2050.0
            StopAll()
            Return
        EndIf
    EndIf
    If phase == 1
        StartTimer(0.18,2)
    EndIf
EndFunction

Int Function Ask(Int localId)
    Message prompt = LocalForm(localId) as Message
    If !prompt
        Return -1
    EndIf
    Return prompt.Show(0,0,0,0,0,0,0,0,0)
EndFunction

Int Function ChooseSize()
    Int n = Ask(0x831)
    If n == 0
        Return 0
    ElseIf n == 1
        Return 3
    ElseIf n == 2
        Return 5
    ElseIf n == 3
        Return 8
    ElseIf n == 4
        Return 9
    ElseIf n == 5
        Return 11
    ElseIf n == 6
        Return 12
    EndIf
    Return -1
EndFunction

Int Function ScaleMap(Float d)
    If d >= 16000.0
        Return 3
    ElseIf d >= 650.0
        Return 2
    ElseIf d >= 24.0
        Return 1
    EndIf
    Return 0
EndFunction

String Function MapTitle(Int level)
    If level == 3
        Return "Earth"
    ElseIf level == 2
        Return "Greater Boston"
    ElseIf level == 1
        Return "Boston Streets"
    EndIf
    Return "Scrap Yard"
EndFunction

Int Function BoardID(Int level, Int region)
    If (region == 2 || region == 3) && (level == 1 || level == 2)
        Return level + 2*region - 1
    EndIf
    Return level
EndFunction

Bool Function Cleared(Int board)
    Return boardGoals && boardTaken && boardGoals[board] > 0 && boardTaken[board] >= boardGoals[board]
EndFunction

; Size sets an upper bound. F8, emergency travel and an oversized ball from
; another world must all pass the same two independent completion checks.
Int Function CourseMap(Float d, Int region = 1)
    Int level = ScaleMap(d)
    If level < 2 || !Cleared(BoardID(1,region))
        If level > 0
            Return 1
        EndIf
        Return 0
    EndIf
    If level == 3 && region == 1 && Cleared(2)
        Return 3
    EndIf
    Return 2
EndFunction

String Function BoardLabel(Int level, Int region)
    If region == 2
        If level == 1
            Return "Far Harbor"
        EndIf
        Return "The Island"
    ElseIf region == 3
        If level == 1
            Return "Nuka-Town USA"
        EndIf
        Return "Nuka-World"
    EndIf
    Return MapTitle(level)
EndFunction

Bool Function ReachMap(Int level, Int entry, Int region = 1)
    If level < 1 || level != CourseMap(diameter,region)
        Return false
    EndIf
    Int board = BoardID(level,region)
    If !ScrapRollRoutes.ToMap(board,entry) || !ScrapRollRoutes.InMap(board)
        Return false
    EndIf
    mapLevel = level
    mapEntry = entry
    courseRegion = region
    site = BoardLabel(level,region)
    visitedMap = level
    Return true
EndFunction

Int Function WatchChoice()
    ; A dropped MessageBoxMenu must never leave the clock and controls
    ; suspended. Use a fresh timer id so an old answer cannot affect a retry.
    choiceSerial += 1
    Int ticket = 5000+choiceSerial
    pendingChoice = ticket
    StartTimer(7.5,ticket)
    Return ticket
EndFunction

Bool Function AnswerChoice(Int ticket)
    If ticket != pendingChoice
        Return false
    EndIf
    pendingChoice = 0
    CancelTimer(ticket)
    Return true
EndFunction

Function CheckChoice(Int ticket)
    If ticket != pendingChoice || !confirmExit || !busy || abort || closing
        Return
    EndIf
    If Utility.IsInMenuMode() || UI.IsMenuOpen("MessageBoxMenu")
        If ticket == pendingChoice
            StartTimer(2.0,ticket)
        EndIf
        Return
    EndIf
    Float now = Utility.GetCurrentRealTime()
    If ticket != pendingChoice || !confirmExit || !busy || abort || closing
        Return
    EndIf
    pendingChoice = 0
    choiceRetries += 1
    stamp = now
    confirmExit = false
    busy = false
    Debug.Notification("Menu unavailable. Please try again.")
EndFunction

Int Function PickRegion()
    Int request = pendingChoice
    Int box = 0x83B
    If ScaleMap(diameter) > 0
        box = 0x83C
    EndIf
    Int count = ScrapRollRoutes.ExtraCount()
    While !abort && !closing && phase == 6
        Int n = Ask(box)
        If pendingChoice != request
            Return 0
        EndIf
        If n != 5 || count == 0
            If n >= 1 && n <= 4
                Return n
            EndIf
            Return 0
        EndIf
        Int page = 0
        While page >= 0 && page*6 < count && phase == 6 && !abort && !closing
            n = Ask(0x870+page)
            If pendingChoice != request
                Return 0
            EndIf
            If n <= 0
                page -= 1
            ElseIf n == 7 && (page+1)*6 < count
                page += 1
            ElseIf n <= 6 && page*6+n <= count
                Return 4+page*6+n
            Else
                Return 0
            EndIf
        EndWhile
    EndWhile
    Return 0
EndFunction

; Freeze the clock while reading the list. Cancel leaves the same live
; objects and the same HUD in place. Only a destination starts a transfer.
Function RegionMenu()
    If busy || closing || abort || phase != 6 || finishQueued || Utility.IsInMenuMode()
        Return
    EndIf
    If busy || closing || abort || phase != 6 || finishQueued || (cityQueued && !won)
        Return
    EndIf
    busy = true
    confirmExit = true
    ReleasePedals()
    emergency = false
    Int token = generation
    Int ticket = WatchChoice()
    Int n = PickRegion()
    If !AnswerChoice(ticket)
        Return
    EndIf
    Utility.Wait(0.22)
    If generation != token || phase != 6 || abort || closing
        confirmExit = false
        Return
    EndIf
    stamp = Utility.GetCurrentRealTime()
    If n == 0 || finishQueued || (cityQueued && !won)
        confirmExit = false
        busy = false
        Return
    EndIf
    TravelRegion(n)
EndFunction

; The caller owns busy. Zero advances the scale, four returns to it
; and all remaining destinations are explicit outdoor region requests.
Function TravelRegion(Int region)
    If !busy || phase != 6 || abort || closing
        Return
    EndIf
    phase = 4
    confirmExit = false
    PauseWorkers()
    Int previous = mapLevel
    Int oldWorld = courseRegion
    Int world = courseRegion
    If region >= 1 && region <= 3
        world = region
    EndIf
    If world < 1 || world > 3
        world = 1
    EndIf
    Int level = CourseMap(diameter,world)
    Bool onCourse = region == 0 || region == 4 || (level > 0 && region >= 1 && region <= 3)
    Bool allowed = true
    If world == 2
        allowed = Game.IsPluginInstalled("DLCCoast.esm")
    ElseIf world == 3
        allowed = Game.IsPluginInstalled("DLCNukaWorld.esm")
    EndIf
    Int targetEntry = 0
    If level == previous && world == oldWorld
        targetEntry = mapEntry
    EndIf
    HideDisplay()
    If controls
        controls.EnableMovement(false)
    EndIf
    BeginCover(region != 0 && region != 4)
    ClearField(false)
    If controls
        controls.EnableMovement(true)
    EndIf
    Bool ok = false
    If !abort && !closing && allowed
        If onCourse
            If level > 0
                ok = ReachMap(level,targetEntry,world)
            Else
                ok = ScrapRollRoutes.Yard()
                If ok
                    mapLevel = 0
                    courseRegion = 1
                    visitedMap = 0
                    site = MapTitle(0)
                EndIf
            EndIf
        Else
            ok = ScrapRollRoutes.Region(region,diameter)
            If ok
                site = ScrapRollRoutes.RegionName(region)
                mapLevel = 0
                courseRegion = world
                ; Custom destinations are an explicit detour. F8 Resume
                ; returns to the current world with its own progress.
                visitedMap = level
            EndIf
        EndIf
        If ok && region != 0 && region != 4
            regionVisits += 1
        EndIf
    EndIf
    If !ok && !abort && !closing
        If allowed && onCourse && level > 0 && ScrapRollRoutes.InMap(BoardID(level,world))
            mapLevel = level
            courseRegion = world
            visitedMap = level
            site = BoardLabel(level,world)
            ok = true
        ElseIf previous > 0 && !ScrapRollRoutes.InMap(BoardID(previous,oldWorld))
            mapLevel = 0
        EndIf
        If region == 0 && !ok
            ; Prevent a failed automatic warp from looping. F8 can retry.
            visitedMap = level
        EndIf
    EndIf
    LoadDisplay()
    If controls
        controls.EnableMovement(false)
    EndIf
    Bool ready = !abort && !closing && ReadyField(ok)
    If ready
        If ok
            If region == 0
                growthTrips += 1
            EndIf
            Hint(site + "    F8  Travel")
        Else
            Hint("Unavailable. F8 to choose again.")
        EndIf
    EndIf
    EndCover(ready)
    If controls
        controls.EnableMovement(true)
    EndIf
    If ready && !abort && !closing
        StartRolling()
    Else
        StopAll()
    EndIf
EndFunction

Int Function ChooseStart()
    mapEntry = 0
    Int n = Ask(0x833)
    If n == 0
        Return 0
    ElseIf n == 1
        Return 13
    ElseIf n > 1 && n < 7
        Return n - 1
    ElseIf n == 7
        n = Ask(0x834)
        If n >= 0 && n < 7
            Return n+6
        EndIf
        Return -2
    EndIf
    Return -1
EndFunction

Int Function RouteIndex(Int n)
    If n < 10
        Return n
    EndIf
    If n == 10
        If !Game.IsPluginInstalled("DLCCoast.esm")
            Return -1
        EndIf
        Return n
    EndIf
    If !Game.IsPluginInstalled("DLCNukaWorld.esm")
        Return -1
    EndIf
    If !Game.IsPluginInstalled("DLCCoast.esm")
        Return n - 1
    EndIf
    Return n
EndFunction

Function Menu()
    If busy || phase != 1
        Return
    EndIf
    busy = true
    CancelTimer(2)
    HideDisplay()
    Destroy(beacon)
    beacon = None
    phase = 2
    While !abort && phase != 4
        If phase == 2
            choice = Ask(0x830)
            If choice == 3
                If Ask(0x837) == 1
                    LeaveForMenu()
                    Return
                EndIf
            ElseIf choice < 0 || choice > 3
                abort = true
            Else
                timed = choice == 1
                live = choice == 2
                phase = 8
            EndIf
        ElseIf phase == 8
            initial = ChooseSize()
            If initial == -1
                phase = 2
            ElseIf initial >= 0
                initialM = gates[initial]
                phase = 3
            EndIf
        ElseIf phase == 3
            place = ChooseStart()
            If place == -1
                phase = 8
            ElseIf place == 13
                site = "Scrap Yard"
                phase = 4
            ElseIf place >= 0
                Int idx = RouteIndex(place)
                If idx < 0
                    Debug.Notification("This destination requires its expansion.")
                ElseIf initialM >= 650.0 && (place == 4 || place == 5 || place == 10 || place == 11)
                    Debug.Notification("Town entrances close at 650 m. Choose an open area.")
                ElseIf place == 8 && initialM >= 9.0
                    Debug.Notification("The Institute entrance closes at 9 m.")
                ElseIf place == 12 && initialM > 1.60
                    Debug.Notification("Nuka-Town Market has a 1.60 m entrance limit.")
                ElseIf place == 9 && initialM > 1.30
                    Debug.Notification("DC Security Office has a 1.30 m entrance limit.")
                Else
                    site = ScrapRollRoutes.Label(idx)
                    phase = 4
                EndIf
            EndIf
        Else
            abort = true
        EndIf
    EndWhile
    If abort
        StopAll()
    Else
        BeginRun()
    EndIf
EndFunction

Int Function TagOf(Int id)
    If id >= 384
        Return 0
    EndIf
    If id >= 256
        Return sourceLabel[id-256].GetFormID()
    EndIf
    If id < 128
        Return tags[id]
    EndIf
    Return tagsB[id - 128]
EndFunction

Int Function TierOf(Int id)
    If id >= 384
        Return actorGrades[id%64]
    EndIf
    If id >= 256
        Return shelfTier[id-256]
    EndIf
    If id < 128
        Return levels[id]
    EndIf
    Return levelsB[id - 128]
EndFunction

Float Function Longness(Int id)
    If id >= 384
        Return 0.55
    EndIf
    If id >= 256
        Return prominence[id-256]
    EndIf
    If id < 128
        Return slender[id]
    EndIf
    Return slenderB[id - 128]
EndFunction

Float Function HeightOf(Int id)
    If id >= 384
        Return 0.0
    EndIf
    If id >= 256
        Return bottom[id-256]
    EndIf
    If id < 128
        Return lift[id]
    EndIf
    Return liftB[id - 128]
EndFunction

Float Function SpanOf(Int id)
    If id >= 384
        Return actorSizes[id%64]
    EndIf
    If id >= 256
        Return outside[id-256]
    EndIf
    If id < 128
        Return span[id]
    EndIf
    Return spanB[id - 128]
EndFunction

Float Function ScaleOf(Int id)
    If id >= 384
        Return 1.0
    EndIf
    If id >= 256
        Return localScale[id-256]
    EndIf
    If id < 128
        Return scales[id]
    EndIf
    Return scalesB[id - 128]
EndFunction

; The control layer is private. Releasing it restores other layers' previous settings.
Bool Function KeepHidden()
    ; Stay hidden during travel as well as on the course. Do not change any
    ; faction, force sneak mode or toggle detection for the rest of the world.
    If !changed || !pilot || !veil || abort || closing
        Return false
    EndIf
    If !pilot.IsGhost()
        pilot.SetGhost(true)
    EndIf
    If !pilot.HasPerk(veil)
        pilot.AddPerk(veil,false)
    EndIf
    Int attempts = 0
    While pilot.IsInCombat() && attempts < 3 && !abort && !closing && changed
        pilot.StopCombatAlarm()
        pilot.StopCombat()
        attempts += 1
        If pilot.IsInCombat()
            Utility.Wait(0.08)
        EndIf
    EndWhile
    Return changed && !abort && !closing && pilot.HasPerk(veil) && pilot.IsGhost() && !pilot.IsInCombat()
EndFunction

Function EnterArcade()
    If changed
        Return
    EndIf
    oldScale = pilot.GetScale()
    oldJump = Game.GetGameSettingFloat("fJumpHeightMin")
    initialGhost = pilot.IsGhost()
    initialPerk = pilot.HasPerk(veil)
    firstView = Game.GetCameraState() == 0
    addedSpeed = 0.0
    cameraSize = 0.0
    changed = true
    If !KeepHidden()
        Debug.Notification("Could not start stealth protection.")
        abort = true
        Return
    EndIf
    controls = InputEnableLayer.Create()
    Game.ForceThirdPerson()
    If controls
        controls.EnableActivate(false)
        controls.EnableFighting(false)
        controls.EnableZKey(false)
        controls.EnableVATS(false)
        controls.EnableFastTravel(false)
        controls.EnableCamSwitch(false)
    EndIf
    pilot.SetScale(0.17)
    If outfitOn
        Costume(true)
    EndIf
    If audioOn
        Music(true)
    EndIf
EndFunction

Bool posed
Bool raised
Float armReach = 15.0
Int keyHits
Int readiness

Function FitGrip()
    Float shellRadius = radius
    If skinLayer
        shellRadius *= 1.02
    EndIf
    armReach = ScrapRollMotion.PalmDistance(shellRadius,raised,0.0)
    If drive
        drive.Tune(armReach,radius,raised)
    EndIf
EndFunction

Function RestoreMotion()
    If raised
        pilot.ChangeAnimArchetype(None)
        raised = false
    EndIf
    If posed
        pilot.ChangeAnimFlavor(None)
        posed = false
    EndIf
EndFunction

Function Push()
    If raised && diameter < 0.36
        pilot.ChangeAnimArchetype(None)
        raised = false
    EndIf
    If !posed && !pilot.IsWeaponDrawn() && !pilot.IsInScene()
        Keyword flavor = Game.GetForm(0xE52D9) as Keyword
        If flavor
            posed = pilot.ChangeAnimFlavor(flavor)
        EndIf
    EndIf
    If posed && !raised && diameter >= 0.36
        Keyword high = Game.GetForm(0x5F763) as Keyword
        If high
            raised = pilot.ChangeAnimArchetype(high)
        EndIf
    EndIf
    FitGrip()
EndFunction

Function Remember(Int pos, Int slot)
    Actor:WornItem old = pilot.GetWornItem(slot,false)
    If old && old.item && (old.item as Armor) && old.item != helmet && clothes.Find(old.item,0) < 0
        clothes[pos] = old.item
    EndIf
EndFunction

; This is a hat only. No head mesh, body, hands, boots or backpack replacement.
Function Costume(Bool on)
    If !helmet || outfitBusy || (on && (abort || closing || !changed))
        Return
    EndIf
    outfitBusy = true
    If on && !clothes
        clothes = new Form[2]
        Remember(0,0)
        Remember(1,16)
        woreHelmet = pilot.IsEquipped(helmet)
        gaveHelmet = pilot.GetItemCount(helmet) == 0
        If gaveHelmet
            pilot.AddItem(helmet,1,true)
        EndIf
        If !woreHelmet
            pilot.EquipItem(helmet,false,true)
        EndIf
    EndIf
    ; A delayed equip can resume after the main teardown has finished.
    If (!on || abort || closing || !changed) && clothes
        If (!woreHelmet || !outfitOn) && pilot.IsEquipped(helmet)
            pilot.UnequipItem(helmet,false,true)
        EndIf
        If gaveHelmet && pilot.GetItemCount(helmet) > 0
            pilot.RemoveItem(helmet,1,true,None)
        EndIf
        Int i = 0
        While i < clothes.Length
            If clothes[i] && pilot.GetItemCount(clothes[i]) > 0 && !pilot.IsEquipped(clothes[i])
                pilot.EquipItem(clothes[i],false,true)
            EndIf
            i += 1
        EndWhile
        clothes = None
    EndIf
    outfitBusy = false
EndFunction

Function Music(Bool on)
    If !track || audioBusy || on == playingTrack || (on && (abort || closing || !changed))
        Return
    EndIf
    audioBusy = true
    If on
        track.Add()
        If abort || closing || !changed
            track.Remove()
            on = false
        EndIf
    Else
        track.Remove()
    EndIf
    playingTrack = on
    audioBusy = false
EndFunction

Function RecenterView()
    ; Re-entering third person reapplies both distance limits when the engine
    ; has pulled the view in. Never flicker through first person on a pickup.
    If workView || phase != 6 || !changed || abort || busy || closing || !pilot
        Return
    EndIf
    If steeringActive
        ReleasePedals()
        If narrowStreet && diameter >= 1.4
            pilot.SetAngle(18.0,0.0,steering[0])
        Else
            pilot.SetAngle(10.0,0.0,steering[0])
        EndIf
    EndIf
    workView = true
    Int born = generation
    If !pilot.IsDead() && !pilot.IsInScene() && !Utility.IsInMenuMode() && phase == 6 && !abort
        Game.ForceFirstPerson()
        Utility.Wait(0.10)
        Int tries = 0
        While tries < 5 && !abort && born == generation && Game.GetCameraState() != 0
            Utility.Wait(0.06)
            tries += 1
        EndWhile
        ; F6 and transfers wait for this worker before restoring the controls.
        Game.ForceThirdPerson()
        If !abort && phase == 6 && born == generation
            Game.UpdateThirdPerson()
            If narrowStreet && diameter >= 1.4 && steeringActive
                Utility.Wait(0.18)
                If !abort && phase == 6 && born == generation
                    pilot.SetAngle(18.0,0.0,steering[0])
                EndIf
            EndIf
            Hint("View reset. Hold F7 to escape.")
        EndIf
    EndIf
    workView = false
EndFunction

Function Tune(Bool force)
    If !changed || abort
        Return
    EndIf
    If !force && Math.Abs(cameraSize - diameter) < (0.025 + 0.055*diameter)
        Return
    EndIf
    cameraSize = diameter
    ; A long car or tree can lift the core while another is on top.
    ; Add headroom in the middle tiers, easing back to the normal wide
    ; view for the map. Movement and jump still use the true radius.
    Float viewRadius = radius
    If radius > 64.0 && radius < 424.0
        If radius <= 264.0
            viewRadius += (radius-64.0)*0.32
        Else
            viewRadius += (424.0-radius)*0.40
        EndIf
    EndIf
    Float zoom = 51.0 + 4.28*viewRadius
    Float vertical = 6.4 + 1.51*viewRadius
    Float side = 14.0
    ; Leave the tiny stages close. Start allowing room for long handles
    ; before the first furniture tier. Interpolate without a camera cut.
    If viewRadius > 32.5
        zoom += (viewRadius-32.5)*3.90
        vertical += (viewRadius-32.5)*4.50
    EndIf
    ; Keep the top of brooms and furniture visible as the long handles
    ; lift the orange sphere. Ease out the extra range before the car tier.
    If radius > 32.5 && radius < 154.0
        If radius < 62.5
            zoom += (radius-32.5)*3.05
        Else
            zoom += 154.0-radius
        EndIf
    EndIf
    If radius > 54.0
        side = 10.0
    EndIf
    Float boost = 1050.0 + radius * 2.10
    Float speed = 41.0 + 3.05*radius
    If speed > 1090.0
        speed = 1090.0
    EndIf
    If narrowStreet && radius > 40.0
        ; City gates have little room behind the pilot. Use a steeper orbit.
        zoom = 108.0+radius*8.50
        vertical = 39.0+radius*3.16
        side = 0.0
    EndIf
    If indoor && !yard
        If zoom > 235
            zoom = 235
        EndIf
        If vertical > 80.0
            vertical = 80.0
        EndIf
        If speed > 75.0
            speed = 75.0
        EndIf
        boost = 585.0
    EndIf
    Game.SetGameSettingFloat("fJumpHeightMin",boost)
    If speedAV
        ; Keep Jump live. The steering integrator supplies translation,
        ; while the actor retains only enough native speed to leave idle.
        If controls
            speed = 0.20-(pilot.GetValue(speedAV)-addedSpeed)
        EndIf
        pilot.ModValue(speedAV,speed-addedSpeed)
        addedSpeed = speed
    EndIf
    ; Only the camera's collision ray and the tiny driver ride the raised
    ; deck. The ball, collectible parents and pickups remain at street level.
    ; The shoulder offset tilts the camera around the focus. Aim down
    ; slightly further on the two miniature boards to include nearby roofs.
    ; Frame the miniature buildings more closely after map travel. Shorten
    ; the height above the core in the same proportion as the zoom radius.
    ; Preserve the open end of the original mouse-wheel range.
    Float farZoom = zoom*1.45
    If mapLevel > 0 && yard
        zoom *= 0.78
        vertical = radius + 0.78*(vertical-radius)
    EndIf
    If focusHeight > 0.0
        vertical += 0.38*focusHeight
    EndIf
    Utility.SetINIFloat("fOverShoulderPosX:Camera",side)
    Utility.SetINIFloat("fOverShoulderPosZ:Camera",vertical)
    Utility.SetINIFloat("fVanityModeMaxDist:Camera",farZoom)
    Utility.SetINIFloat("fVanityModeMinDist:Camera",zoom)
    Game.UpdateThirdPerson()
EndFunction

Function LeaveArcade()
    If !changed
        Return
    EndIf
    Int t = 0
    While (audioBusy || outfitBusy) && t < 30
        Utility.Wait(0.05)
        t += 1
    EndWhile
    Music(false)
    RestoreMotion()
    If focusHeight > 0.0
        pilot.SetAlpha(1.0,false)
        focusHeight = 0.0
    EndIf
    Costume(false)
    If controls
        controls.Reset()
        controls.Delete()
        controls = None
    EndIf
    If oldScale > 0
        pilot.SetScale(oldScale)
    EndIf
    If !initialPerk && pilot.HasPerk(veil)
        pilot.RemovePerk(veil)
    EndIf
    If !initialGhost
        pilot.SetGhost(false)
    EndIf
    If speedAV && addedSpeed != 0
        pilot.ModValue(speedAV,-addedSpeed)
        addedSpeed = 0
    EndIf
    Game.SetGameSettingFloat("fJumpHeightMin",oldJump)
    If firstView
        Game.ForceFirstPerson()
    Else
        Game.ForceThirdPerson()
    EndIf
    changed = false
EndFunction

Function ResetCamera()
    ; These four values are the stock defaults of the dedicated profile.
    Utility.SetINIFloat("fOverShoulderPosX:Camera",0.0)
    Utility.SetINIFloat("fOverShoulderPosZ:Camera",0.0)
    Utility.SetINIFloat("fVanityModeMinDist:Camera",0)
    Utility.SetINIFloat("fVanityModeMaxDist:Camera",150)
    Game.UpdateThirdPerson()
EndFunction

; A transfer changes the scenery, not the round. Only a new round or
; final teardown may discard pending contacts and inventory labels.
Function ResetPending()
    cityQueued = false
    nextIn = 0
    nextOut = 0
    processingAt = 0
    looseItem = -1
    looseLabel = ""
    processingItem = -1
    processingLabel = ""
    processingPin = None
    inboxPins = None
    inboxTitles = None
    inboxBoards = None
    processingBoard = 0
EndFunction

Function ResetBoard()
    pathSample = None
    viewRestores = 0
    ResetPending()
    mapLevel = 0
    visitedMap = 0
    courseRegion = 1
    If place == 10
        courseRegion = 2
    ElseIf place == 11 || place == 12
        courseRegion = 3
    EndIf
    boardGoals = new Int[8]
    boardTaken = new Int[8]
    activeBoard = 0
    boardProgress = 0
    boardGoal = 0
    growthTrips = 0
    regionVisits = 0
    coverCount = 0
    coverFallback = 0
    earlyCredits = 0
    resultCredits = 0
    acceptedHits = 0
    ignoredCities = 0
    collected = 0
    diameter = initialM
    radius = CourseDiameter(diameter) * 34.995625
    grade = initial
    volume = diameter*diameter*diameter
    style = -1
    progress = 0
    personal = 0
    If timed
        personal = records[initial]
    EndIf
    pitch = 0
    updates = 0
    motionTicks = 0
    fieldTicks = 0
    lost = 0
    wrong = 0
    earned = 0
    scans = 0
    shellCount = 0
    sunk = 0
    scheduled = 0
    scattered = 0
    sweptAway = 0
    streetTaken = 0
    vehiclesTaken = 0
    nextRetire = 0
    won = false
    quick = false
    emergency = false
    movement = 0
    cameraSize = 0
    pieces = new ObjectReference[20]
    shellPins = new Form[20]
    actorGrades = new Int[64]
    actorSizes = new Float[64]
    actorScales = new Float[64]
    actorBases = new ActorBase[64]
    actorLoose = new Bool[64]
    actorCrouch = new Bool[64]
    actorWeapon = new Bool[64]
    bodyYaw = new Float[64]
    bodyX = new Float[64]
    bodyY = new Float[64]
    bodyZ = new Float[64]
    poseW = new Float[64]
    poseX = new Float[64]
    poseY = new Float[64]
    poseZ = new Float[64]
    normalU = new Float[64]
    normalV = new Float[64]
    normalH = new Float[64]
    bodyRise = new Float[64]
    actorBound = 0
    actorCopies = 0
    actorStep = 0
    actorQuery = 0
    actorFallback = 0
    actorLive = 0
    actorHidden = false
    actorSources = new Actor[64]
    actorBodies = new Actor[64]
    actorStandins = new Actor[64]
    actorFirstSize = new Float[64]
    actorRejoins = 0
    actorRetries = 0
    tracePosX = new Float[64]
    tracePosY = new Float[64]
    tracePosZ = new Float[64]
    traceWidth = new Float[64]
    traceSize = new Float[64]
    traceFootX = new Float[64]
    traceFootY = new Float[64]
    traceFootZ = new Float[64]
    footContacts = 0
    sweptLoose = 0
    deniedSight = 0
    pastContact = 0
    streetQueries = 0
    missedSize = 0
    failedBorrow = 0
    tracePosW = new Float[64]
    tracePosI = new Float[64]
    tracePosJ = new Float[64]
    tracePosK = new Float[64]
    actorNames = new String[64]
    actorQueue = new Int[8]
    actorFront = 0
    actorBack = 0
    actorNext = 0
    actorHits = 0
    actorMounts = 0
    actorScans = 0
    actorCandidates = 0
    actorMisses = 0
    actorReleases = 0
    actorSeen = 0
    actorLast = 0
    actorTitle = ""
    propEffects = new VisualEffect[16]
    heldEffects = new VisualEffect[20]
    activeEffects = 0
    fxPlaced = 0
    fxFailed = 0
    kept = new Int[20]
    age = new Int[20]
    burial = new Int[20]
    reduced = 0
    cancelledMounts = 0
    If !borrowed || borrowed.Length != 8
        borrowed = new ObjectReference[8]
    Else
        RestoreLandscape()
    EndIf
    claimedSolid = new Bool[8]
    resourcesTaken = 0
    restoredCount = 0
    borrowedCount = 0
    groveTaken = 0
    original = new Float[20]
    lever = new Float[20]
    sizeOnPin = new Float[20]
    firstReach = new Float[20]
    ; The last entry adds the outer skin to the minimum ground clearance.
    radOffset = new Float[21]
    currentRise = 0
    peakRise = 0
    maxDrift = 0
    lagAngle = 0
    rollRate = 0
    sideSpeed = 0
    spinY = 0
    spinZ = 0
    Int n = 0
    While n < kept.Length
        kept[n] = -1
        n += 1
    EndWhile
    props = new ObjectReference[16]
    objects = new Int[16]
    fx = new Float[16]
    fy = new Float[16]
    fz = new Float[16]
    reach = new Float[16]
    fieldScale = new Float[16]
    inbox = new Int[40]
    inboxBoards = new Int[40]
    processingBoard = 0
    credit = new Int[40]
    inboxPins = new Form[40]
    inboxTitles = new String[40]
    info = ""
    pickup = ""
    lastWasLot = false
    lastInfo = ""
    noteCount = -1
    noteNext = 0
    lastHUD = 0
    infoTo = 0
    elapsed = 0
    clock = 0
    If timed
        clock = 180
    EndIf
EndFunction

Bool Function YardReplay()
    ; A second round in the loaded yard needs no cell transfer. Do not
    ; move the actor or rebuild the original return marker on this path.
    If !changed || !yard || place != 13 || !pilot || !ScrapRollRoutes.InYard()
        Return false
    EndIf
    Cell here = pilot.GetParentCell()
    If !here || !here.IsAttached() || !pilot.Is3DLoaded()
        Return false
    EndIf
    ; Off the supported deck, use the ordinary guarded landing instead.
    Float z = pilot.GetPositionZ()
    Return z >= -24.0 && z <= 128.0 && Math.Abs(pilot.GetPositionX()) <= 12276.0 && Math.Abs(pilot.GetPositionY()) <= 12276.0
EndFunction

Bool Function FaceYard()
    If pilot.IsDead() || pilot.IsInScene() || pilot.IsBleedingOut() || pilot.IsUnconscious() || pilot.GetSitState() != 0 || !Game.IsMovementControlsEnabled() || Game.IsVATSPlaybackActive()
        Return false
    EndIf
    Float x = pilot.GetPositionX()
    Float y = pilot.GetPositionY()
    Float turn = 0.0
    If x*x + y*y > 40000.0
        turn = ScrapRollMotion.Aim(-x,-y)
        If turn < 0.0
            turn += 360.0
        EndIf
    EndIf
    pilot.SetAngle(0.0,0.0,turn)
    Return true
EndFunction

Function BeginRun()
    busy = true
    Bool fromMap = mapLevel > 0
    Bool hereAgain = YardReplay()
    generation += 1
    abort = false
    ResetBoard()
    PrepareLibrary()
    LoadDisplay()
    RememberHome()
    If !home || home.IsDeleted()
        Debug.Notification("No return point. Try starting in an open area.")
        StopAll()
        Return
    EndIf
    Frame(4)
    EnterArcade()
    Bool arrived = false
    Bool cover = place == 10 || place == 11 || place == 12 || (fromMap && place == 0)
    If !abort && cover
        BeginCover(place == 10 || place == 11 || place == 12)
    EndIf
    If !abort
        If fromMap && place == 0
            arrived = ReturnHome()
            site = "Vault 111"
        ElseIf hereAgain
            arrived = FaceYard()
        ElseIf place == 13
            arrived = ScrapRollRoutes.Yard()
        Else
            arrived = ScrapRollRoutes.GoAtSize(RouteIndex(place),diameter)
        EndIf
    EndIf
    If !arrived && !abort
        Debug.Notification("Destination unavailable. Press F6 to choose again.")
        abort = true
    EndIf
    If !abort
        If !ReadyField((place != 0 || fromMap) && !hereAgain)
            Debug.Notification("No usable course here. Press F6 in an open area.")
            abort = true
        EndIf
    EndIf
    If abort
        StopAll()
        Return
    EndIf
    If cover
        EndCover(true)
    EndIf
    phase = 5
    Int t = 3
    While t > 0 && !abort
        clock = t
        If !Frame(5) && t == 3
            Debug.Notification(site + "    " + ScrapRollHud.LengthM(diameter) + "    Ready!")
        EndIf
        Utility.Wait(0.95)
        t -= 1
    EndWhile
    If abort
        StopAll()
        Return
    EndIf
    clock = 0
    Frame(5)
    If timed
        clock = 180
    EndIf
    StartRolling()
EndFunction

Function Restart()
    If busy
        Return
    EndIf
    busy = true
    HideDisplay()
    ClearField(true)
    phase = 1
    busy = false
    Menu()
EndFunction

Bool Function SteerKey(Int code, Bool down, Float duration = 0.0)
    If !steering
        Return false
    EndIf
    Int slot
    If code == 87
        slot = 2
    ElseIf code == 83
        slot = 3
    ElseIf code == 65
        slot = 4
    ElseIf code == 68
        slot = 5
    Else
        Return false
    EndIf
    If screenSince >= 0.0
        Return true
    EndIf
    ; Papyrus can complete a release before an earlier short press runs.
    ; Count each key separately so typing W never consumes an A or D edge.
    Float[] wheel = steering
    Int[] pushed = pedalDown
    Int[] lifted = pedalUp
    If !wheel || !pushed || !lifted || !steeringActive
        Return false
    EndIf
    Float[] releasedAt = keyReleasedAt
    Float grace = 0.68
    If slot < 4
        ; Several short pedal taps can arrive in one frame with their
        ; releases ahead of the presses. Match the whole burst in order.
        grace = 1.60
    EndIf
    If down
        If lifted[slot] > pushed[slot] && Utility.GetCurrentRealTime()-releasedAt[slot] > grace
            ; An expired orphan cannot cancel the next real press.
            lifted[slot] = pushed[slot]
            discardedReleases += 1
        EndIf
        pushed[slot] += 1
        inputCount += 1
        If pushed[slot] > lifted[slot]
            If slot >= 4
                wheel[24+slot] = 0.0
            EndIf
            ; A fresh turn also cancels a missed opposite-direction release.
            ; W and S stay independent so simultaneous pedals still brake.
            If slot == 4
                wheel[5] = 0.0
            ElseIf slot == 5
                wheel[4] = 0.0
            EndIf
            wheel[slot] = 1.0
        EndIf
        If lifted[slot] >= pushed[slot] || busy || confirmExit || wheel[1] <= 0.0
            wheel[slot] = 0.0
        EndIf
    Else
        If slot < 4
            wheel[slot] = 0.0
        EndIf
        Float released = Utility.GetCurrentRealTime()
        If lifted[slot] >= pushed[slot]
            Bool duplicateEdge = releasedAt[slot] > 0.0 && released-releasedAt[slot] < 0.065
            If duplicateEdge && slot < 4 && duration != pedalSpan[slot]
                duplicateEdge = false
            EndIf
            If duration > 0.60 || duration <= 0.0 || busy || confirmExit || duration > released-pedalStart+0.012 || duplicateEdge
                If lifted[slot] > pushed[slot] && (duration > 0.60 || released-releasedAt[slot] > grace)
                    lifted[slot] = pushed[slot]
                EndIf
                discardedReleases += 1
                Return true
            EndIf
            If slot >= 4 || released-releasedAt[slot] > grace || lifted[slot] >= pushed[slot]+4
                lifted[slot] = pushed[slot]
            EndIf
        EndIf
        releasedAt[slot] = released
        lifted[slot] += 1
        Bool early = lifted[slot] > pushed[slot]
        Bool active = wheel[slot] > 0.0
        wheel[slot] = 0.0
        pedalSpan[slot] = duration
        ; A short turn can start and finish between two movement samples.
        ; Reconcile only the outstanding interval, without rotating twice.
        If (active || early) && slot >= 4 && duration > 0.0 && duration < 3.0 && !busy && !confirmExit
            Float left = duration
            If active
                left -= wheel[24+slot]
            EndIf
            If left > 0.56
                left = 0.56
            ElseIf left < -0.32
                left = -0.32
            EndIf
            If slot == 4
                wheel[30] -= left
            Else
                wheel[30] += left
            EndIf
        EndIf
        ; The VM can defer a pending press for several frames. A release
        ; may pair with one matching short press during the next 680 ms.
        If lifted[slot] < pushed[slot]
            lifted[slot] = pushed[slot]
        EndIf
    EndIf
    Return true
EndFunction

Function ReleasePedals()
    If steering
        steering[2] = 0.0
        steering[3] = 0.0
        steering[4] = 0.0
        steering[5] = 0.0
        steering[6] = 0.0
        steering[7] = 0.0
        steering[8] = 0.0
        steering[28] = 0.0
        steering[29] = 0.0
        steering[30] = 0.0
        ; Recenter and modal choices consume the old key state. Never carry
        ; an unpaired down or up edge across a reset or a world transfer.
        If pedalDown && pedalUp && keyReleasedAt
            Int k = 2
            While k < 6
                pedalUp[k] = pedalDown[k]
                keyReleasedAt[k] = 0.0
                k += 1
            EndWhile
        EndIf
        pedalStart = Utility.GetCurrentRealTime()
    EndIf
EndFunction

Function DisableSteering()
    steeringActive = false
    If steering
        steering[1] = 0.0
        ReleasePedals()
    EndIf
    If wheelControl && controls
        controls.EnableMovement(true)
    EndIf
    wheelControl = false
EndFunction

Function SetSteering(Bool starting)
    If starting && controls && phase == 6 && !closing && !abort
        pedalDown = new Int[6]
        pedalUp = new Int[6]
        pedalSpan = new Float[6]
        keyReleasedAt = new Float[6]
        discardedReleases = 0
        steering = new Float[31]
        steering[0] = pilot.GetAngleZ()
        steering[1] = 1.0
        If yard
            steering[11] = 1.0
        ElseIf indoor
            steering[11] = -1.0
        EndIf
        inputCount = 0
        pedalStart = Utility.GetCurrentRealTime()
        wheelControl = true
        controls.EnableMovement(true)
        If phase == 6 && !closing && !abort
            steeringActive = true
        EndIf
    EndIf
EndFunction

Function StartRolling()
    If abort
        StopAll()
        Return
    EndIf
    finishQueued = won && !timed && processingItem < 0
    emergency = false
    refreshing = false
    busy = false
    traceStart = 0
    traceEnd = 0
    traceHead = 0
    phase = 6
    SetSteering(true)
    screenSince = -1.0
    revealRequested = false
    stamp = Utility.GetCurrentRealTime()
    lastMove = stamp
    lastService = stamp
    If drive
        drive.Begin(pilot,armReach,radius,pathSample,lever,radOffset,socketsX,socketsY,socketsZ,raised,steering)
    EndIf
    If !nativeLots && (yard || mapLevel > 0 || StarterGround() || courseCount > 0)
        StartTimer(0.02,4)
    EndIf
    StartTimer(0.03,5)
    StartTimer(0.04,6)
    StartTimer(0.05,7)
    StartTimer(0.07,8)
    StartTimer(0.2,9)
    StartTimer(0.015,12)
    If actorBridge > 0 && mapLevel == 0
        StartTimer(0.13,13)
    EndIf
    If !yard && mapLevel == 0 && (live || looseLedger)
        StartTimer(0.14,10)
    EndIf
EndFunction

Float Function CourseDiameter(Float metres)
    ; In the Commonwealth a course metre is 69.99125 units. At 12 m start
    ; compressing the view without a cut. The board stays below 17 m even
    ; in a long timed round. The logical diameter and score never shrink.
    If metres <= 12.0
        Return metres
    EndIf
    Return 12.0 + 5.0*(1.0-Math.Pow(12.0/metres,0.20))
EndFunction

Float Function MapScale()
    If diameter <= 12.0
        Return 1.0
    EndIf
    Return radius/(34.995625*diameter)
EndFunction

Int Function MaterialId()
    ; Metric covers are purely visual. IDs follow tools/pile.py GATES.
    If diameter < 9.0
        Return 0x823
    EndIf
    If diameter >= 25190.0
        Return 0xA28
    EndIf
    If diameter >= 20650.0
        Return 0xA27
    EndIf
    If diameter >= 16930.0
        Return 0xA26
    EndIf
    If diameter >= 13880.0
        Return 0xA25
    EndIf
    If diameter >= 11380.0
        Return 0xA24
    EndIf
    If diameter >= 9330.0
        Return 0xA23
    EndIf
    If diameter >= 7650.0
        Return 0xA22
    EndIf
    If diameter >= 6270.0
        Return 0xA21
    EndIf
    If diameter >= 5140.0
        Return 0xA20
    EndIf
    If diameter >= 4210.0
        Return 0xA1F
    EndIf
    If diameter >= 3450.0
        Return 0xA1E
    EndIf
    If diameter >= 2830.0
        Return 0xA1D
    EndIf
    If diameter >= 2320.0
        Return 0xA1C
    EndIf
    If diameter >= 1900.0
        Return 0xA1B
    EndIf
    If diameter >= 1560.0
        Return 0xA1A
    EndIf
    If diameter >= 1280.0
        Return 0xA19
    EndIf
    If diameter >= 1050.0
        Return 0xA18
    EndIf
    If diameter >= 865.0
        Return 0xA17
    EndIf
    If diameter >= 710.0
        Return 0xA16
    EndIf
    If diameter >= 581.0
        Return 0xA15
    EndIf
    If diameter >= 476.0
        Return 0xA14
    EndIf
    If diameter >= 389.0
        Return 0xA13
    EndIf
    If diameter >= 318.0
        Return 0xA12
    EndIf
    If diameter >= 260.0
        Return 0xA11
    EndIf
    If diameter >= 212.0
        Return 0xA10
    EndIf
    If diameter >= 174.0
        Return 0xA0F
    EndIf
    If diameter >= 142.0
        Return 0xA0E
    EndIf
    If diameter >= 116.0
        Return 0xA0D
    EndIf
    If diameter >= 95.0
        Return 0xA0C
    EndIf
    If diameter >= 78.0
        Return 0xA0B
    EndIf
    If diameter >= 64.0
        Return 0xA0A
    EndIf
    If diameter >= 52.0
        Return 0xA09
    EndIf
    If diameter >= 43.0
        Return 0xA08
    EndIf
    If diameter >= 35.0
        Return 0xA07
    EndIf
    If diameter >= 29.0
        Return 0xA06
    EndIf
    If diameter >= 24.0
        Return 0xA05
    EndIf
    If diameter >= 20.0
        Return 0xA04
    EndIf
    If diameter >= 16.5
        Return 0xA03
    EndIf
    If diameter >= 13.5
        Return 0xA02
    EndIf
    If diameter >= 11.0
        Return 0xA01
    EndIf
    Return 0xA00
EndFunction

Float Function Front()
    Return armReach
EndFunction

Function AnchorView()
    px = pilot.GetPositionX()
    py = pilot.GetPositionY()
    pz = pilot.GetPositionZ()
    If yard
        pz = 0
    EndIf
    floorZ = pz
    yaw = pilot.GetAngleZ()
    stepX = Math.Sin(yaw)
    stepY = Math.Cos(yaw)
    rx = px + stepX*Front()
    ry = py + stepY*Front()
    rz = pz + radius + 0.6
    Float[] previousSpin = pathSample
    pathSample = new Float[27]
    pathSample[26] = focusHeight
    pathSample[0] = rx
    pathSample[1] = ry
    pathSample[2] = rz
    pathSample[3] = stepX
    pathSample[4] = stepY
    pathSample[5] = yaw
    pathSample[8] = pz
    pathSample[10] = peakRise
    pathSample[12] = maxDrift
    pathSample[17] = yaw
    ScrapRollMotion.CarryRotation(previousSpin,pathSample)
    pitch = pathSample[6]
    spinY = pathSample[16]
    spinZ = pathSample[17]
    pathSample[22] = px
    pathSample[23] = py
    trackX = rx
    trackY = ry
    trackZ = pz
    endX = rx
    endY = ry
    trackDirX = stepX
    trackDirY = stepY
    trackDistance = 0.0
EndFunction

Bool Function CheckEvents(Bool arrival)
    ; The first five verified triggers belong to DialogueDiamondCityEntrance.
    ; Recheck them before enabling play inside the stadium, including when
    ; landing there from a nearby office. Other worlds use the normal refresh.
    Bool stadium = activeWorld && activeWorld.GetFormID() == 0x00000F94
    If arrival && !stadium
        Return true
    EndIf
    Bool ok = ScrapRollArcade.Prepare()
    If stadium && !ok && !abort && !closing
        Utility.Wait(0.12)
        ok = ScrapRollArcade.Prepare()
    EndIf
    Return !stadium || ok
EndFunction

Bool Function WaitForView(Bool routed, Bool returning)
    ; A correct cell and a live HUD can still be hidden under FaderMenu.
    ; Do not start the clock, camera switch or countdown behind that cover.
    Int checks = 0
    Int covered = 0
    Bool requested = false
    While checks < 215 && (!abort || returning) && !shuttingDown
        Bool ready = pilot.Is3DLoaded() && UI.IsMenuOpen("HUDMenu") && !UI.IsMenuOpen("LoadingMenu") && !Utility.IsInMenuMode()
        If ready && !UI.IsMenuOpen("FaderMenu")
            Return true
        EndIf
        If ready && routed && !requested && !pilot.IsInScene()
            Cell landing = pilot.GetParentCell()
            If landing && landing.IsAttached()
                covered += 1
                If covered >= 32
                    ; Only on our own confirmed travel, after successive stable
                    ; checks. Use one ordinary fade-in, never close a menu.
                    requested = true
                    Game.FadeOutGame(false,true,0.0,1.0,false)
                EndIf
            Else
                covered = 0
            EndIf
        Else
            covered = 0
        EndIf
        Utility.Wait(0.20)
        checks += 1
    EndWhile
    Return false
EndFunction

Bool Function ReadyField(Bool routed)
    ; A world load can rebuild the Scaleform stack before the camera
    ; settles. Restore our own fully closed frame behind the stock fade.
    If coverOpen && coverName != "" && !abort && !closing && !UI.IsMenuOpen(coverName)
        UI.OpenMenu(coverName)
        Int tries = 0
        While !UI.IsMenuOpen(coverName) && tries < 16 && !abort
            Utility.WaitMenuMode(0.04)
            tries += 1
        EndWhile
        If UI.IsMenuOpen(coverName)
            Var[] hold = new Var[1]
            hold[0] = 68
            UI.Invoke(coverName,"root1.gotoAndPlay",hold)
        EndIf
    EndIf
    If !WaitForView(routed,false) || abort
        Return false
    EndIf
    If !KeepHidden()
        Return false
    EndIf
    activeCell = pilot.GetParentCell()
    activeWorld = pilot.GetWorldSpace()
    yard = mapLevel > 0 || ScrapRollRoutes.InYard()
    ; Recognize the raised markers at runtime. Stock locations and earlier
    ; flat test cells never acquire the miniature board's height offset.
    Float nextFocus = 0.0
    If mapLevel == 1 && courseRegion == 1 && pilot.GetPositionZ() > 680.0
        nextFocus = 768.0
    ElseIf (mapLevel == 2 || mapLevel == 1) && pilot.GetPositionZ() > 500.0
        nextFocus = 576.0
    EndIf
    If nextFocus > 0.0
        pilot.SetAlpha(0.0,false)
    ElseIf focusHeight > 0.0
        pilot.SetAlpha(1.0,false)
    EndIf
    focusHeight = nextFocus
    indoor = activeCell && activeCell.IsInterior()
    narrowStreet = activeWorld && !yard && (activeWorld == Game.GetForm(0x54BD5) || activeWorld == ScrapRollRoutes.Lookup(0xB0F,1))
    If !CheckEvents(true)
        Debug.Notification("Round stopped. Stadium triggers are still active.")
        Return false
    EndIf
    pilot.SetScale(0.17)
    Game.ForceThirdPerson()
    Utility.Wait(0.50)
    Push()
    Tune(true)
    ; Crossing camera modes reapplies both zoom bounds immediately. Do this
    ; before spawning the sphere so a large start cannot cover the countdown.
    If !indoor || yard || diameter >= 1.0
        Game.ForceFirstPerson()
        Utility.Wait(0.22)
        ; An exterior load can still be blending the third-person camera.
        ; Do not issue the return request on top of that blend.
        Int viewWait = 0
        While Game.GetCameraState() != 0 && viewWait < 5 && !abort
            Utility.Wait(0.07)
            viewWait += 1
        EndWhile
        Game.ForceThirdPerson()
        Utility.Wait(0.25)
        Game.UpdateThirdPerson()
        If narrowStreet && diameter >= 1.4 && !abort
            pilot.SetAngle(18.0,0.0,pilot.GetAngleZ())
        EndIf
    EndIf
    AnchorView()
    If !BuildOrb() || !drive
        Return false
    EndIf
    nextSpawn = 0
    nextPick = 0
    courseCount = 0
    previousGrade = grade
    blockSlot = 0
    OpenLots()
    If !yard && mapLevel == 0
        SeedStarters()
    ElseIf !nativeLots
        Seed(8)
    EndIf
    Return !abort
EndFunction

Bool Function ChangeSkin(Int skin)
    ; One cover hangs on the same pivot as the twenty retained silhouettes.
    ; A retry can leave the old cover visible without changing the carrier.
    If !orb || !pivotRoot || !pivotRoot.Is3DLoaded() || abort || (phase != 6 && phase != 4)
        Return false
    EndIf
    If skin < 0xA00 || skin > 0xA28
        Return false
    EndIf
    Int born = generation
    ObjectReference coat = pivotRoot.PlaceAtNode("REF_ATTACH_NODE",LocalForm(skin),1,false,false,true,false)
    Int tries = 0
    While coat && !coat.Is3DLoaded() && tries < 24 && !abort && born == generation
        Utility.Wait(0.025)
        tries += 1
    EndWhile
    If !coat || !coat.Is3DLoaded() || born != generation || abort || (phase != 6 && phase != 4)
        Destroy(coat)
        Return false
    EndIf
    coat.SetScale(pivotRadius/64.0)
    coat.AttachTo(orb)
    If abort || born != generation || (phase != 6 && phase != 4)
        Destroy(coat)
        Return false
    EndIf
    ObjectReference old = skinLayer
    skinLayer = coat
    radOffset[20] = 0.0
    style = skin
    Destroy(old)
    Return true
EndFunction

Bool Function BuildOrb()
    Int born = generation
    Int skin = MaterialId()
    ObjectReference root = pilot.PlaceAtMe(LocalForm(0x823),1,false,true,true)
    If !root
        Return false
    EndIf
    ; Attachment data uses the parent's first loaded world transform. Sampling
    ; nodes on a moving parent would apply its displacement and spin twice.
    ObjectReference basis = pilot.PlaceAtMe(LocalForm(0x825),1,false,true,true)
    If !basis
        Destroy(root)
        Return false
    EndIf
    Float ox = rx
    Float oy = ry
    Float oz = rz
    Float r = radius
    Float frameZ = oz
    ; Keep small attachments above the scale floor in the map tiers.
    ; Build a hidden reference frame at 0.75, then move only the ball
    ; to its actual center and size after its first child has linked.
    If r < 48.0
        r = 48.0
        frameZ -= 112.0
    EndIf
    root.SetPosition(ox,oy,frameZ)
    root.SetScale(r/64.0)
    root.SetAngle(0,0,0)
    basis.SetPosition(ox,oy,frameZ)
    basis.SetScale(r/64.0)
    basis.SetAngle(0,0,0)
    root.EnableNoWait(false)
    basis.EnableNoWait(false)
    Int n = 0
    While (!root.Is3DLoaded() || !basis.Is3DLoaded()) && n < 30 && !abort && born == generation
        Utility.Wait(0.055)
        n += 1
    EndWhile
    If !root.Is3DLoaded() || !basis.Is3DLoaded() || !basis.HasNode("SRPin0") || abort || born != generation
        Destroy(root)
        Destroy(basis)
        Return false
    EndIf
    ; The engine fixes the attachment frame when the very first child
    ; connects. Seat a tiny, collisionless child at the center before any
    ; motion. All later mounts are measured from this same frame.
    ObjectReference anchor = root.PlaceAtNode("REF_ATTACH_NODE",pinCarrier,1,false,false,true,true)
    n = 0
    While anchor && !anchor.Is3DLoaded() && n < 24 && !abort && born == generation
        Utility.Wait(0.025)
        n += 1
    EndWhile
    If !anchor || !anchor.Is3DLoaded() || abort || born != generation
        Destroy(anchor)
        Destroy(root)
        Destroy(basis)
        Return false
    EndIf
    ObjectReference previous = orb
    ObjectReference oldBasis = pivotRoot
    ObjectReference oldLock = originLock
    Destroy(skinLayer)
    skinLayer = None
    radOffset[20] = 0.0
    originLock = anchor
    pivotRoot = basis
    pivotRadius = r
    If drive
        drive.Halt()
    EndIf
    If frameZ != oz
        root.SetScale(radius/64.0)
        root.SetPosition(ox,oy,oz)
    EndIf
    If previous && phase == 6
        ; The pilot may have advanced while a replacement loaded.
        root.SetPosition(pathSample[0],pathSample[1],pathSample[2])
    EndIf
    root.SetAngle(pathSample[6],pathSample[16],pathSample[17])
    orb = root
    drive = root as ScrapRollDrive
    If previous
        FitGrip()
    EndIf
    If phase == 6 && drive
        drive.Begin(pilot,armReach,radius,pathSample,lever,radOffset,socketsX,socketsY,socketsZ,raised,steering)
    EndIf
    style = 0x823
    If skin != style && !abort && born == generation
        ChangeSkin(skin)
    EndIf
    If previous
        previous.StopTranslation()
        previous.DisableNoWait(false)
    EndIf
    n = 0
    ; Always detach every old child before deleting the previous root.
    ; Interrupting a swap must skip new mounts without discarding the slots.
    While n < kept.Length
        If kept[n] >= 0
            ReleaseArt(pieces[n],n,true)
            Destroy(pieces[n])
            pieces[n] = None
            lever[n] = 0.0
            If !abort && born == generation
                If WearStep(kept[n],age[n]) < 3
                    Mount(n,kept[n])
                Else
                    If kept[n] >= 384
                        ReleaseBody(kept[n],true)
                    EndIf
                    kept[n] = -1
                    shellPins[n] = None
                    shellCount -= 1
                    sunk += 1
                EndIf
            EndIf
        EndIf
        n += 1
    EndWhile
    If previous
        previous.Delete()
    EndIf
    Destroy(oldLock)
    Destroy(oldBasis)
    Return !abort && born == generation
EndFunction

Float Function Spacing()
    Return 27.0 + 0.84*radius
EndFunction

Int Function NextItem()
    Int t = grade
    If grade == gates.Length-1
        If !won && mapLevel == 3
            Return boundaries[grade]
        EndIf
        t -= 1
    ElseIf grade > 0 && scheduled % 7 == 6
        t -= 1
    ElseIf grade > 2 && scheduled % 13 == 12
        t -= 2
    EndIf
    ; A map can start at its own minimum size. Keep the first buildings
    ; and islands legible, even on the occasional lower-grade pick.
    If mapLevel == 1 && t < 18
        t = 18
    ElseIf mapLevel == 2 && t < 23
        t = 23
    EndIf
    If scheduled % 5 == 0 && highlights[t] >= 0
        Return highlights[t]
    EndIf
    If libraryReady && t < 17 && scheduled%3 == 2
        Int optionalItem = FromShelf(t)
        If optionalItem >= 256
            Return optionalItem
        EndIf
    EndIf
    Int first = boundaries[t]
    Int last = boundaries[t+1]-1
    If first < last
        Return Utility.RandomInt(first,last)
    EndIf
    Return first
EndFunction

; Only these eight slots own disposable outdoor help. Stock references go
; through Salvage and must never reach the Delete() path.
Float scatterX
Float scatterY
Int scatterTurn
Int scattered
Int sweptAway

Bool Function StarterGround()
    Return !yard && !indoor && mapLevel == 0 && diameter < gates[5] && grade < 5
EndFunction

Int Function StarterItem()
    ; The first five catalog bands are entirely stock Fallout4.esm MISC.
    ; Use the current band, with a bias towards the recognisable small set.
    Int t = grade
    If t == 0
        Int roll = Utility.RandomInt(0,9)
        If roll < 7
            Return roll
        EndIf
        Return Utility.RandomInt(24,27)
    EndIf
    Int startIndex = boundaries[t]
    Int finishIndex = boundaries[t+1]-1
    If finishIndex > startIndex+15 && Utility.RandomInt(0,3) != 0
        finishIndex = startIndex+15
    EndIf
    Return Utility.RandomInt(startIndex,finishIndex)
EndFunction

Bool Function ScatterOne(Int slot, Bool opening, Int id)
    If abort || generation != id || props[slot] || !StarterGround()
        Return false
    EndIf
    Int item = StarterItem()
    Form stockForm = Game.GetForm(TagOf(item))
    If !stockForm || !safeList.HasForm(stockForm) || TierOf(item) > grade
        Return false
    EndIf
    Float spread = 44.0 + 1.95*radius
    Float dist = spread * Utility.RandomInt(115,222) * 0.01
    Float arc = Utility.RandomInt(-67,67)
    ; A few objects close enough to spot from the starting camera, plus
    ; wider side pockets. New pockets appear only as the ball travels.
    If opening
        If slot == 0
            dist = spread*0.72
            arc = Utility.RandomInt(-9,9)
        ElseIf slot < 3
            dist = spread*Utility.RandomInt(97,146)*0.01
            arc = (slot*2-3)*Utility.RandomInt(23,52)
        ElseIf slot < 5
            arc = (slot*2-7)*Utility.RandomInt(82,138)
        ElseIf slot == 5
            dist = spread*1.83
            arc = Utility.RandomInt(-6,6)
        Else
            dist = spread*2.42
            arc = (slot*2-13)*Utility.RandomInt(14,38)
        EndIf
    ElseIf scatterTurn%3 == 0
        arc = Utility.RandomInt(-9,9)
    ElseIf scatterTurn%5 == 0
        arc = Utility.RandomInt(50,120)
    EndIf
    Float fwd = Math.Cos(arc)*dist
    Float side = Math.Sin(arc)*dist
    Float tx = rx + stepX*fwd + stepY*side
    Float ty = ry + stepY*fwd - stepX*side
    Float tz = floorZ
    Float apart = 19.0 + radius*0.52
    Int i = 0
    While i < 8
        If props[i] && (fx[i]-tx)*(fx[i]-tx)+(fy[i]-ty)*(fy[i]-ty) < apart*apart
            Return false
        EndIf
        i += 1
    EndWhile
    ObjectReference extra = pilot.PlaceAtMe(stockForm,1,false,true,true)
    If !extra
        Return false
    EndIf
    ; Keep the real model and gravity. A blocked starter cannot enter
    ; inventory or be scored twice by the native reference scanner.
    extra.BlockActivation(true,true)
    extra.SetAngle(0.0,0.0,Utility.RandomInt(-179,180))
    extra.SetPosition(tx,ty,tz+HeightOf(item)+11.0)
    If abort || generation != id || !StarterGround() || (phase != 4 && phase != 5 && phase != 6)
        Destroy(extra)
        Return false
    EndIf
    fx[slot] = tx
    fy[slot] = ty
    fz[slot] = tz
    fieldScale[slot] = 1.0
    reach[slot] = 3.2 + 0.23*SpanOf(item)
    objects[slot] = item
    props[slot] = extra
    courseCount += 1
    scattered += 1
    extra.EnableNoWait(false)
    Return true
EndFunction

Function SeedStarters()
    scatterX = rx
    scatterY = ry
    scatterTurn = 0
    Int i = 0
    While i < 8 && !abort && StarterGround()
        ScatterOne(i,true,generation)
        i += 1
    EndWhile
EndFunction

Function TendStarters(Int id)
    Int refreshSlot = 0
    While id == generation && phase == 6 && !abort
        Bool retireAll = !StarterGround()
        Float limit = 227.0 + 4.4*radius
        Int emptySlot = -1
        Int n = 0
        While n < 8 && id == generation && phase == 6
            ObjectReference extra = props[n]
            If extra
                ; Sample one pair per pass after the Havok drop, never all
                ; positions on the frame-sensitive contact thread.
                If !retireAll && (n == refreshSlot || n == refreshSlot+1) && extra.Is3DLoaded()
                    fx[n] = extra.GetPositionX()
                    fy[n] = extra.GetPositionY()
                    fz[n] = extra.GetPositionZ()-HeightOf(objects[n])
                EndIf
                Float dx = fx[n]-rx
                Float dy = fy[n]-ry
                Float dz = fz[n]-floorZ
                If (retireAll || dx*dx+dy*dy > limit*limit || dz*dz > 14400.0) && props[n] == extra
                    props[n] = None
                    courseCount -= 1
                    sweptAway += 1
                    Destroy(extra)
                EndIf
            EndIf
            If !props[n] && emptySlot < 0
                emptySlot = n
            EndIf
            n += 1
        EndWhile
        If retireAll
            Return
        EndIf
        refreshSlot = (refreshSlot+2)%8
        Float walkedX = rx-scatterX
        Float walkedY = ry-scatterY
        Float spacingNeeded = 24.0 + radius*0.88
        If emptySlot >= 0 && walkedX*walkedX+walkedY*walkedY >= spacingNeeded*spacingNeeded && AcceptingContacts()
            scatterTurn += 1
            If ScatterOne(emptySlot,false,id)
                scatterX = rx
                scatterY = ry
            EndIf
        EndIf
        Utility.Wait(0.16)
    EndWhile
EndFunction

Function Seed(Int count)
    If grade == gates.Length-1 && !won && mapLevel == 3
        If cityQueued
            Return
        EndIf
        count = 1
    ElseIf (mapLevel == 1 || mapLevel == 2) && count >= 5
        count = 12
    ElseIf grade >= 17 && count > 5
        count = 5
    EndIf
    trackDistance = 1.12*radius + 14.0
    While courseCount < count && nextSpawn < props.Length && !abort
        If !SpawnProp(nextSpawn)
            Return
        EndIf
        nextSpawn += 1
    EndWhile
EndFunction

Function FaceCity(ObjectReference tile, Float heading)
    ; Raise the forward edge in the pilot's frame. The native Euler order
    ; would otherwise tip the map toward a fixed compass point.
    Float half = heading*0.5
    Float c = Math.Cos(half)
    Float s = Math.Sin(half)
    Float[] pose = new Float[22]
    pose[18] = c*Math.Cos(24.0)
    pose[19] = c*Math.Sin(24.0)
    pose[20] = -s*Math.Sin(24.0)
    pose[21] = -s*Math.Cos(24.0)
    ScrapRollMotion.WriteAngles(pose)
    tile.SetAngle(pose[6],pose[16],pose[17])
EndFunction

Bool Function SpawnProp(Int index)
    If props[index] || abort
        Return false
    EndIf
    Int item = NextItem()
    Float side = 0.0
    Int pat = scheduled % 8
    Float lane = radius * 0.52 + 2.2
    If pat == 1 || pat == 6
        side = lane
    ElseIf pat == 3 || pat == 5
        side = -lane
    ElseIf pat == 7
        side = lane*1.6
    EndIf
    Float gap = Spacing()
    Float gapAhead = (endX-rx)*stepX + (endY-ry)*stepY
    If gapAhead < 1.12*radius + 15.0
        gapAhead = 1.12*radius + 15.0
    EndIf
    If gapAhead > gap*(props.Length+1) + radius
        gapAhead = gap*2 + 1.12*radius
    EndIf
    ; Three real, collectible fronts per block. Only the middle plot
    ; advances the street. Flanking lots share that row and the same
    ; bounded display pool, so steering into a side street works too.
    Bool blocks = mapLevel == 1 || mapLevel == 2
    If blocks
        If blockSlot == 0
            gapAhead += 1.55*gap
            side *= 0.52
        Else
            gapAhead = (endX-rx)*stepX + (endY-ry)*stepY
            side = radius * (2.12 + (pat % 3)*0.29)
            If blockSlot == 1
                side = -side
            EndIf
        EndIf
    Else
        gapAhead += gap
    EndIf
    Bool city = item == boundaries[gates.Length-1]
    Float heading = yaw
    If city
        gapAhead = 4.55*radius
        side = -1.08*radius
    EndIf
    Float x = rx + gapAhead*stepX
    Float y = ry + gapAhead*stepY
    Float height = floorZ
    Float factor = MapScale()
    Float a = ScaleOf(item)*factor
    Form f = DisplayModel(item)
    VisualEffect effect = Projection(item,f)
    If effect
        f = pinCarrier
    EndIf
    ObjectReference spawned = pilot.PlaceAtMe(f,1,false,true,true)
    If !spawned
        Return false
    EndIf
    If a != 1.0
        spawned.SetScale(a)
    EndIf
    Float tx = x + stepY*side
    Float ty = y - stepX*side
    If mapLevel > 0
        height = 13.0
    EndIf
    If city
        ; On the Earth board the ring is fixed on the East Coast.
        tx = -4372.0
        ty = 5543.0
        heading = 0.0
        ; Raise the far edge enough to read the coastline from behind the ball.
        spawned.SetPosition(tx,ty,height + 0.27*SpanOf(item)*factor + 0.6)
        FaceCity(spawned,heading)
    Else
        spawned.SetPosition(tx,ty,height + HeightOf(item)*factor + 0.45)
        spawned.SetAngle(0,0,yaw + 168 + (scheduled*37 % 25))
    EndIf
    If abort || (phase != 4 && phase != 5 && phase != 6)
        Destroy(spawned)
        Return false
    EndIf
    spawned.EnableNoWait(false)
    If effect
        If !ProjectOn(effect,spawned)
            Destroy(spawned)
            Return false
        EndIf
        ; An idle node needs a transform update after its effect attaches.
        Utility.Wait(0.075)
        spawned.SetAngle(0,0,yaw + 168 + (scheduled*37 % 25))
        propEffects[index] = effect
    EndIf
    fx[index] = tx
    fy[index] = ty
    fz[index] = height
    fieldScale[index] = factor
    reach[index] = 3.2 + 0.18*SpanOf(item)*factor
    objects[index] = item
    props[index] = spawned
    courseCount += 1
    scheduled += 1
    If !blocks || blockSlot == 0
        endX = x
        endY = y
    EndIf
    If blocks
        blockSlot = (blockSlot+1)%3
    EndIf
    Return true
EndFunction

; Placement is a bounded stream. Turning leaves room to backtrack while providing a
; fresh line ahead. Only references created by SpawnProp are ever removed here.
Function PrepareFinal(Int id)
    ; One Boston outline replaces the traffic left by the previous tier.
    ; Keep Boston on its gold ring even if the player turns away or passes it.
    ; Travel and already queued hits win races.
    Int n = 0
    Int free = -1
    Bool present = false
    While n < props.Length && id == generation && phase == 6 && !abort && !won
        ObjectReference obj = props[n]
        If obj
            If objects[n] == boundaries[grade] && !present
                present = true
            ElseIf obj == props[n]
                props[n] = None
                courseCount -= 1
                ReleaseArt(obj,n,false)
                Destroy(obj)
            EndIf
        EndIf
        If !props[n] && free < 0
            free = n
        EndIf
        n += 1
    EndWhile
    If !present && !cityQueued && !won && !abort && id == generation && phase == 6 && free >= 0
        SpawnProp(free)
    EndIf
EndFunction

Function RefreshScale(Int n, Float factor, Int id)
    ; Resize a single old display prop per pass. Collision follows its mesh.
    ; Do not change a real reference or rescale an effect after disposal.
    ObjectReference itemRef = props[n]
    Int item = objects[n]
    Float a = ScaleOf(item)*factor
    Float bottomZ = fz[n]+HeightOf(item)*factor+0.45
    Float range = 3.2 + 0.18*SpanOf(item)*factor
    If itemRef && itemRef == props[n] && id == generation && phase == 6 && !abort
        fieldScale[n] = factor
        reach[n] = range
        itemRef.SetScale(a)
        If itemRef == props[n] && id == generation && phase == 6
            itemRef.SetPosition(fx[n],fy[n],bottomZ)
        EndIf
    EndIf
EndFunction

Function Populate(Int id)
    If nativeLots
        Return
    EndIf
    workProps = true
    If !yard && mapLevel == 0
        TendStarters(id)
        workProps = false
        Return
    EndIf
    Int p = 0
    Int delay = 0
    While generation == id && phase == 6
        If grade == gates.Length-1 && !won && mapLevel == 3
            PrepareFinal(id)
            Utility.Wait(0.13)
        Else
            Int goal = 12
            Float factor = MapScale()
            If grade >= 17
                goal = 5
            EndIf
            Bool blocks = mapLevel == 1 || mapLevel == 2
            Float sideLimit = 2.25
            If blocks
                goal = 4
                sideLimit = 15.0
            EndIf
            Int refreshProp = -1
            Bool turning = (trackDirX*stepX + trackDirY*stepY) < 0.78
            Bool obsolete = previousGrade != grade
            Float gap = Spacing()
            Float limit = gap*18 + 2*radius
            If turning || obsolete
                trackDirX = stepX
                trackDirY = stepY
                endX = rx
                endY = ry
                previousGrade = grade
                blockSlot = 0
                delay = 0
            EndIf
            Int n = 0
            Int ahead = 0
            Int free = -1
            Int retire = -1
            Float worst = 0
            While n < props.Length
                If !props[n]
                    If free < 0
                        free = n
                    EndIf
                Else
                    If refreshProp < 0 && fieldScale[n]*0.85 > factor
                        refreshProp = n
                    EndIf
                    Float dx = fx[n]-rx
                    Float dy = fy[n]-ry
                    Float d = dx*stepX + dy*stepY
                    Float side = dx*stepY - dy*stepX
                    Float ds = dx*dx + dy*dy
                    Float dz = fz[n]-floorZ
                    If d > 0 && side*side < gap*gap && dz*dz < 1600
                        ahead += 1
                    EndIf
                    If ds > worst && (d < -radius - 30.0 || ds > limit*limit || side*side > gap*gap*sideLimit || dz*dz > 3600)
                        retire = n
                        worst = ds
                    EndIf
                EndIf
                n += 1
            EndWhile
            If generation == id && phase == 6
                If retire >= 0 && (free < 0 || worst > limit*limit)
                    ObjectReference old = props[retire]
                    If old
                        props[retire] = None
                        courseCount -= 1
                        ReleaseArt(old,retire,false)
                        Destroy(old)
                        free = retire
                    EndIf
                EndIf
                If refreshProp >= 0 && refreshProp != retire && props[refreshProp]
                    RefreshScale(refreshProp,factor,id)
                EndIf
                If free >= 0 && (ahead < goal || (blocks && blockSlot != 0)) && delay <= 0 && (grade < gates.Length-1 || won || mapLevel != 3)
                    If !SpawnProp(free)
                        delay = 3
                        Utility.Wait(0.15)
                    EndIf
                Else
                    If delay > 0
                        delay -= 1
                    EndIf
                    Utility.Wait(0.12)
                EndIf
            EndIf
        EndIf
    EndWhile
    workProps = false
EndFunction

; Older yard plugins have no lot lists. Leave those maps, Earth and all
; ordinary courses on the existing seed/populate path.
Function OpenLots()
    nativeLots = None
    activeBoard = BoardID(mapLevel,courseRegion)
    boardGoal = 0
    boardProgress = 0
    guideLot = 0
    guideDistance = 0.0
    guidePass = 0
    guideCursor = 0
    If (mapLevel != 1 && mapLevel != 2) || !ScrapRollRoutes.InMap(activeBoard)
        Return
    EndIf
    Int listID = 0x1A00 + activeBoard
    ; Keep the course keys relative to the linked map block. Derive its
    ; runtime base once, including the current load order.
    FormList available = LocalForm(0x79E000 + listID) as FormList
    If !available || available.GetSize() == 0
        Return
    EndIf
    nativeLots = available
    yardOffset = available.GetFormID() - listID
    If !lotMasks
        lotMasks = new Int[16]
        Int n = 1
        lotMasks[0] = 1
        While n < 16
            lotMasks[n] = 2*lotMasks[n-1]
            n += 1
        EndWhile
    EndIf
    lotBase = ScrapRollLots.First(activeBoard)
    activeLast = None
    If activeBoard == 1
        If !cityFirst
            cityFirst = new Int[128]
            cityLast = new Int[128]
        EndIf
        activeFirst = cityFirst
        activeLast = cityLast
    ElseIf activeBoard == 2
        If !reliefFirst
            reliefFirst = new Int[128]
            reliefLast = new Int[128]
        EndIf
        activeFirst = reliefFirst
        activeLast = reliefLast
    ElseIf activeBoard == 4
        If !islandCity
            islandCity = new Int[128]
        EndIf
        activeFirst = islandCity
    ElseIf activeBoard == 5
        If !islandLand
            islandLand = new Int[128]
        EndIf
        activeFirst = islandLand
    ElseIf activeBoard == 6
        If !parkCity
            parkCity = new Int[128]
        EndIf
        activeFirst = parkCity
    ElseIf activeBoard == 7
        If !parkLand
            parkLand = new Int[128]
        EndIf
        activeFirst = parkLand
    EndIf
    yardLod = ScrapRollLod.Start(activeBoard)
    If available.GetSize() == ScrapRollLots.Size(activeBoard)
        boardGoals[activeBoard] = available.GetSize()
        boardProgress = boardTaken[activeBoard]
        boardGoal = boardGoals[activeBoard]
        lotResults = new Int[128]
        lotRanges = new Float[128]
        lotKeys = new Int[35]
    EndIf
EndFunction

; Only the original persistent yard parent is ever disabled. Its children
; follow XESP. A dynamic pin, scenery copy or wrong-stage parent fails the
; ID and list checks and cannot be mistaken for a new contact.
Function TakeLot(ObjectReference hit, Int id)
    Form base = hit.GetBaseObject()
    If !base
        Return
    EndIf
    Int baseID = base.GetFormID()
    Int index = baseID - yardOffset - lotBase
    Int[] claims = activeFirst
    If index < 0 || index >= 4096 || hit.GetFormID() != baseID+8192
        Return
    EndIf
    If index >= 2048
        index -= 2048
        claims = activeLast
    EndIf
    If !claims
        Return
    EndIf
    Int word = index / 16
    Int bit = lotMasks[index%16]
    If (claims[word]/bit)%2 != 0 || hit.IsDisabled() || hit.IsDeleted() || hit.GetParentCell() != activeCell || !nativeLots.HasForm(base)
        Return
    EndIf
    Form pin = Game.GetForm(baseID+16384)
    If !pin
        Return
    EndIf
    ; Some game builds expose neither STAT's FULL through the reference
    ; or pin. Resolve the surveyed lot, never the unrelated scoring bonus.
    String title = ScrapRollLots.Title(baseID-yardOffset)
    If title == ""
        title = hit.GetDisplayName()
    EndIf
    If title == ""
        title = pin.GetName()
    EndIf
    If title == ""
        title = "Lot " + ((baseID-yardOffset)%4096)
    EndIf
    Int bonus = NextItem()
    Int tail = (nextIn+1)%inbox.Length
    If tail == nextOut || TierOf(bonus) > grade || !AcceptingContacts() || generation != id || phase != 6 || abort
        Return
    EndIf
    ; Commit the complete ring entry before any native visibility call.
    ; DisableNoWait may still be pending when the next query sees this lot.
    claims[word] += bit
    inbox[nextIn] = bonus
    inboxPins[nextIn] = pin
    inboxBoards[nextIn] = activeBoard
    inboxTitles[nextIn] = title
    nextIn = tail
    acceptedHits += 1
    scheduled += 1
    If yardLod
        If lotKeys
            ScrapRollLod.ForgetKey(yardLod,lotKeys,yardLod.Find(hit,3))
        EndIf
        ScrapRollLod.Hide(yardLod,hit)
    EndIf
    hit.DisableNoWait(false)
EndFunction

; The generated spatial index and both bitsets use local STAT IDs. Keep
; the engine query below as a fallback for other, unindexed courses.
Bool Function ClaimedLot(Int lotID)
    Int index = lotID - lotBase
    If index < 0 || index >= 4096
        Return true
    EndIf
    Int[] words = activeFirst
    If index >= 2048
        index -= 2048
        words = activeLast
    EndIf
    Return !words || (words[index/16]/lotMasks[index%16])%2 != 0
EndFunction

Function ScanIndexed(Int id, Float x0, Float y0, Float dx, Float dy)
    If !orb || abort || confirmExit || finishQueued || (nextIn+1)%inbox.Length == nextOut
        Return
    EndIf
    Int size = ScrapRollLots.Query(activeBoard,x0,y0,dx,dy,1.28*radius,lotResults,lotRanges)
    Int n = 0
    While n < size && generation == id && phase == 6 && !abort && !finishQueued && (nextIn+1)%inbox.Length != nextOut
        Int lotID = lotResults[n]
        If !ClaimedLot(lotID)
            ObjectReference hit = Game.GetForm(yardOffset+lotID+8192) as ObjectReference
            If hit
                TakeLot(hit,id)
            EndIf
        EndIf
        n += 1
    EndWhile
EndFunction

; Query around the ball's current position, independently of its swept
; contact path. On the regional map the same buildings appear much smaller.
; Reduce the detailed radius again as the camera pulls away during growth.
Int Function UpdateBuildings(Int id, Float x, Float y)
    Float near = 1970.0-(radius-442.0)*3.0
    If mapLevel == 2
        near = 1280.0-(radius-516.0)*3.0
    EndIf
    If near < 920.0
        near = 920.0
    ElseIf near > 2000.0
        near = 2000.0
    EndIf
    Int count = ScrapRollLots.Query(activeBoard,x,y,0.0,0.0,near+540.0,lotResults,lotRanges)
    Int n = 0
    Int nearest = 0
    Float best = 100000000.0
    While n < count
        Int lotID = lotResults[n]
        Bool claimed = ClaimedLot(lotID)
        If !claimed && lotRanges[n] < best
            best = lotRanges[n]
            nearest = lotID
        EndIf
        If claimed || !ScrapRollLots.Paired(lotID)
            lotResults[n] = 0
        EndIf
        n += 1
    EndWhile
    If phase != 6 || generation != id || abort || confirmExit || finishQueued
        Return 0
    EndIf
    If nearest > 0
        ConsiderLot(nearest)
    EndIf
    Int switched = ScrapRollLod.IndexedTick(yardLod,lotKeys,lotResults,lotRanges,count,near,yardOffset)
    detailSwitches += switched
    Return switched
EndFunction

Function ScanLots(Int id, Float x0, Float y0, Float dx, Float dy, Float sq)
    If !orb || abort || confirmExit || finishQueued || (nextIn+1)%inbox.Length == nextOut
        Return
    EndIf
    ; The engine query is spherical around a raised orb. Test the actual
    ; contact in deck space against the swept path, with a small lot margin.
    Float contact = radius*1.28
    Float search = radius*1.9 + 96.0
    If sq > 0.09*radius*radius
        search += Math.Sqrt(sq)
    EndIf
    ObjectReference[] nearby = orb.FindAllReferencesOfType(nativeLots,search)
    Int n = 0
    While nearby && n < nearby.Length && generation == id && phase == 6 && !abort && !finishQueued && (nextIn+1)%inbox.Length != nextOut
        ObjectReference hit = nearby[n]
        If hit
            Float ax = hit.GetPositionX()-x0
            Float ay = hit.GetPositionY()-y0
            If sq > 0.01
                Float k = (ax*dx+ay*dy)/sq
                If k > 1.0
                    k = 1.0
                EndIf
                If k > 0.0
                    ax -= dx*k
                    ay -= dy*k
                EndIf
            EndIf
            If ax*ax+ay*ay <= contact*contact
                TakeLot(hit,id)
            EndIf
        EndIf
        n += 1
    EndWhile
EndFunction

; Re-enable exactly the lots taken in this round. Empty words need no
; engine lookups. F8 preserves both the ledger and the disabled parents.
Function RestoreLots(Int[] claims, Int first)
    Int word = 0
    While claims && word < claims.Length
        Int bits = claims[word]
        Int baseID = yardOffset + first + word*16
        While bits > 0
            If bits%2 == 1
                ObjectReference hit = Game.GetForm(baseID+8192) as ObjectReference
                If hit && hit.GetBaseObject() == Game.GetForm(baseID)
                    hit.EnableNoWait(false)
                    ScrapRollLod.Restore(yardLod,hit)
                EndIf
            EndIf
            bits = bits/2
            baseID += 1
        EndWhile
        word += 1
    EndWhile
EndFunction

Function CloseLots(Bool forget)
    If yardLod
        ScrapRollLod.Stop(yardLod)
    EndIf
    If forget
        If !returningToMenu
            RestoreLots(cityFirst,0x4000)
            RestoreLots(cityLast,0x4800)
            RestoreLots(reliefFirst,0x5000)
            RestoreLots(reliefLast,0x5800)
            RestoreLots(islandCity,0x104000)
            RestoreLots(islandLand,0x105000)
            RestoreLots(parkCity,0x204000)
            RestoreLots(parkLand,0x205000)
        EndIf
        cityFirst = None
        cityLast = None
        reliefFirst = None
        reliefLast = None
        islandCity = None
        islandLand = None
        parkCity = None
        parkLand = None
        boardGoals = None
        boardTaken = None
    EndIf
    activeFirst = None
    activeLast = None
    activeBoard = 0
    boardProgress = 0
    boardGoal = 0
    guideLot = 0
    yardLod = None
    lotResults = None
    lotRanges = None
    lotKeys = None
    nativeLots = None
EndFunction

; Use the entire swept path so a tiny collectible cannot fall between polling frames.
; Keep an exact first contact. In a crowd, look for a nearby clear point
; on the same surface. This translates the feet without changing the pose.
Float Function NearestBody(Int ix, Float x, Float y, Float z)
    Float alignment = -1.0
    Int n = 0
    While n < actorBases.Length
        If n != ix && actorBases[n]
            Float dot = normalU[n]*x + normalV[n]*y + normalH[n]*z
            If dot > alignment
                alignment = dot
            EndIf
        EndIf
        n += 1
    EndWhile
    Return alignment
EndFunction

Function SpaceBody(Int ix, Float x, Float y, Float z)
    normalU[ix] = x
    normalV[ix] = y
    normalH[ix] = z
    Float nearest = NearestBody(ix,x,y,z)
    If nearest < 0.82
        Return
    EndIf
    Float flat = Math.Sqrt(x*x + y*y)
    Float tx = 1.0
    Float ty = 0.0
    If flat > 0.0001
        tx = -y/flat
        ty = x/flat
    EndIf
    Int n = 0
    While n < 8 && nearest >= 0.82
        Float angle = 135.0*n + 180.0*(ix%2)
        Float along = Math.Cos(angle)*0.6614378
        Float across = Math.Sin(angle)*0.6614378
        Float a = 0.75*x + tx*along - ty*z*across
        Float b = 0.75*y + ty*along + tx*z*across
        Float c = 0.75*z + (x*ty-y*tx)*across
        Float proximity = NearestBody(ix,a,b,c)
        If proximity < nearest
            nearest = proximity
            normalU[ix] = a
            normalV[ix] = b
            normalH[ix] = c
        EndIf
        n += 1
    EndWhile
EndFunction

; Save the point of contact in ball space. No actor ever needs to run to
; the ball's original position. The same local frame survives a map change.
Function RecordBody(Int ix, Float x, Float y, Float z, Float high, Float thick, Float[] sample)
    Float w = sample[3]
    Float i = sample[4]
    Float j = sample[5]
    Float k = sample[6]
    If w == 0 && i == 0 && j == 0 && k == 0
        w = 1.0
    EndIf
    poseW[ix] = w
    poseX[ix] = -i
    poseY[ix] = -j
    poseZ[ix] = -k
    Float u = x-sample[0]
    Float v = y-sample[1]
    Float fit = radius*1.04/actorSizes[ix]
    If fit > 1.0
        fit = 1.0
    EndIf
    Float middle = high*0.50
    Float expose = thick*0.52*fit
    If high < actorSizes[ix]*0.68
        ; Crawlers carry most of their volume close to their legs.
        middle = high*0.32
        expose = 0.0
    EndIf
    Float h = z+middle-sample[2]
    Float extent = Math.Sqrt(u*u+v*v+h*h)
    ; Clip the body center to the surface. Keep its own upright, crawling
    ; or leaning orientation, even at the underside of the rolling ball.
    If extent < radius*0.22
        u = stepX
        v = stepY
        h = 0.23
        extent = Math.Sqrt(u*u+v*v+h*h)
    EndIf
    u /= extent
    v /= extent
    h /= extent
    Float a = (1.0-2.0*(j*j+k*k))*u + 2.0*((i*j+w*k)*v+(i*k-w*j)*h)
    Float b = (1.0-2.0*(i*i+k*k))*v + 2.0*((i*j-w*k)*u+(j*k+w*i)*h)
    Float c = (1.0-2.0*(i*i+j*j))*h + 2.0*((i*k+w*j)*u+(j*k-w*i)*v)
    SpaceBody(ix,a,b,c)
    Float f = 1.0+expose/radius
    Float foot = middle*fit/radius
    bodyX[ix] = normalU[ix]*f-2.0*(i*k-w*j)*foot
    bodyY[ix] = normalV[ix]*f-2.0*(j*k+w*i)*foot
    bodyZ[ix] = normalH[ix]*f-(1.0-2.0*(i*i+j*j))*foot
    ; Ground response belongs to the occupied contact, independent of the
    ; numbered storage slot. Keep broad, flexible bodies below rigid poles.
    Float bodyReach = (expose+fit*(thick+Math.Abs(h)*(0.5*high-thick)))/radius
    If bodyReach > 0.46
        bodyReach = 0.46
    ElseIf bodyReach < 0.04
        bodyReach = 0.04
    EndIf
    bodyRise[ix] = bodyReach
EndFunction

; Created actors can follow a parent directly. A reference authored in a
; cell needs a created display actor. Use that individual's resolved base
; and equipment. Inventory changes below only ever target our new actor.
Function DiscardStandin(Int ix)
    Actor own = actorStandins[ix]
    actorStandins[ix] = None
    If own && own != pilot && own != actorSources[ix] && !own.IsDeleted() && own.IsCreated()
        Destroy(own)
    EndIf
EndFunction

Actor Function DisplayBody(Int ix)
    Actor source = actorSources[ix]
    Actor model = actorStandins[ix]
    If model && (model.IsDeleted() || model == pilot || model == source)
        actorStandins[ix] = None
        model = None
    EndIf
    If !model && ScrapRollDrive.CanRide(source,pilot)
        ; Never move the original reference or change its outfit.
        actorLoose[ix] = source.SetRestrained(true)
        If actorLedger.HasForm(source)
            source.SetAlpha(1.0,false)
        EndIf
        actorLive += 1
        Return source
    EndIf
    ActorBase visualBase = actorBases[ix]
    If !visualBase
        Return None
    EndIf
    Bool reused = model != None
    If reused
        ; Only move the visual we created. Never teleport the world actor.
        model.MoveTo(pilot,0.0,0.0,0.0,false)
    Else
        model = pilot.PlaceAtMe(visualBase,1,false,true,true) as Actor
        If !model || model == pilot || model == source || !model.IsCreated()
            Return None
        EndIf
        actorStandins[ix] = model
        model.SetGhost(true)
        model.BlockActivation(true,true)
        model.SetNotShowOnStealthMeter(true)
        model.SetHeadTracking(false)
        model.SetRestrained(true)
    EndIf
    actorBodies[ix] = model
    model.SetAngle(0.0,0.0,bodyYaw[ix])
    If !reused
        Float originalScale = model.GetScale()
        If originalScale > 0.001
            model.SetScale(actorScales[ix]/originalScale)
        EndIf
    EndIf
    model.EnableNoWait(false)
    Int guard = 0
    While !model.Is3DLoaded() && guard < 56 && !abort
        Utility.Wait(0.025)
        guard += 1
    EndWhile
    If !model.Is3DLoaded() || abort
        DiscardStandin(ix)
        actorBodies[ix] = None
        Return None
    EndIf
    model.SetRestrained(true)
    model.SetAlpha(0.0,false)
    If !reused
        ScrapRollDrive.MatchOutfit(source,model,pilot,actorBodies,ix)
        If abort || actorBodies[ix] != model
            Return None
        EndIf
    EndIf
    If actorCrouch[ix]
        model.StartSneaking()
    EndIf
    If actorWeapon[ix]
        model.DrawWeapon()
    EndIf
    If reused
        actorRejoins += 1
    Else
        actorCopies += 1
    EndIf
    Return model
EndFunction

ObjectReference Function SeatBody(Int item)
    Int ix = item%64
    actorStep = 1
    Actor model = DisplayBody(ix)
    actorStep = 2
    If !model
        actorMisses += 1
        Return None
    EndIf
    actorBodies[ix] = model
    ; A dedicated parent must own a REF_ATTACH_NODE. Its first child fixes
    ; the basis at the actor's real feet with no change of posture or yaw.
    ObjectReference holder = ScrapRollDrive.BodyPivot(model,LocalForm(0x825))
    actorStep = 4
    If !holder || !holder.Is3DLoaded() || abort || !pivotRoot
        Destroy(holder)
        ReleaseBody(item,false)
        actorMisses += 1
        Return None
    EndIf
    actorStep = 6
    Float[] q = new Float[22]
    q[18] = poseW[ix]
    q[19] = poseX[ix]
    q[20] = poseY[ix]
    q[21] = poseZ[ix]
    ScrapRollDrive.FitBody(model,holder,pivotRoot,q,pivotRadius*bodyX[ix],pivotRadius*bodyY[ix],pivotRadius*bodyZ[ix])
    actorStep = 8
    Return holder
EndFunction

Function ConfirmBody(Int item)
    Int ix = item%64
    Actor source = actorSources[ix]
    If source
        actorBound = source.GetFormID()
        If !actorLedger.HasForm(source)
            actorLedger.AddForm(source)
        EndIf
    EndIf
    If source != actorBodies[ix]
        If source && !source.IsDeleted()
            source.SetAlpha(0.0,false)
            actorHidden = true
        EndIf
        actorBodies[ix].SetAlpha(1.0,false)
    EndIf
    actorStep = 9
    actorMounts += 1
EndFunction

Function ReleaseBody(Int item, Bool forget)
    If item < 384 || !actorBodies
        Return
    EndIf
    Int ix = item%64
    Actor model = actorBodies[ix]
    Actor source = actorSources[ix]
    If model && model != pilot
        If model == source
            ; Deleting the small parent releases the render attachment.
            ; Retain the receipt and the current region's collection ledger.
            If actorLoose[ix]
                source.SetRestrained(false)
            EndIf
            actorLoose[ix] = false
            If actorLedger.HasForm(source) && !source.IsDeleted()
                source.SetAlpha(0.0,false)
                actorHidden = true
            EndIf
        ElseIf model == actorStandins[ix] && !model.IsDeleted()
            model.SetAlpha(0.0,false)
            model.DisableNoWait(false)
        EndIf
        actorBodies[ix] = None
        actorReleases += 1
    EndIf
    If forget
        If actorStandins[ix]
            DiscardStandin(ix)
        EndIf
        If source && !actorLedger.HasForm(source) && !source.IsDeleted()
            ; Already smaller than the exposed shell, still a single pickup.
            actorLedger.AddForm(source)
            source.SetAlpha(0.0,false)
            actorHidden = true
        EndIf
        actorSources[ix] = None
        actorBases[ix] = None
        actorNames[ix] = ""
    EndIf
EndFunction

Function ClearActors(Bool forget)
    If actorBridge == 0 || !actorSources
        Return
    EndIf
    ; Only unaccepted contacts belong to the departing cell. Score entries
    ; and retained bodies continue through doors, rescues and F8 trips.
    While actorFront != actorBack
        Int ix = actorQueue[actorFront]%64
        actorFront = (actorFront+1)%actorQueue.Length
        actorSources[ix] = None
        actorBases[ix] = None
        actorNames[ix] = ""
    EndWhile
    If forget
        If actorSeen > 0
            Int n = actorLedger.GetSize()
            While n > 0
                n -= 1
                Actor old = actorLedger.GetAt(n) as Actor
                If old && old != pilot && !old.IsDeleted()
                    old.SetAlpha(1.0,false)
                EndIf
            EndWhile
            actorLedger.Revert()
        EndIf
        If actorScans > 0
            actorDiscoveries.Revert()
        EndIf
        Int k = 0
        While k < actorStandins.Length
            If actorStandins[k]
                DiscardStandin(k)
            EndIf
            k += 1
        EndWhile
        actorSources = None
        actorBases = None
        actorBodies = None
        actorStandins = None
    EndIf
EndFunction

; Diagnostic snapshot read by the offline gameplay tests.
Function InspectActors()
    Int[] snapshot = new Int[15]
    snapshot[0] = actorScans
    snapshot[1] = actorCandidates
    snapshot[2] = actorSeen
    snapshot[3] = actorMounts
    snapshot[4] = actorMisses
    snapshot[5] = lost
    snapshot[7] = actorLive
    snapshot[8] = actorCopies
    snapshot[9] = actorStep
    snapshot[10] = actorLast
    snapshot[12] = actorReleases
    snapshot[13] = actorBound
    snapshot[14] = actorFallback
    Int n = 0
    If actorBodies
        While n < actorBodies.Length
            If actorBodies[n]
                snapshot[6] += 1
            EndIf
            n += 1
        EndWhile
    EndIf
    actorReport = snapshot
EndFunction

; Body dimensions are measured on the actual live reference. Head, legs
; and equipment are not inferred from the name. Stock gates distinguish
; the two small creatures whose longest game bounds are both 64 units.
Float Function BodyGate(Int raceID, Float extent, Float scale)
    Float need
    If raceID == 0x4716C
        need = 0.92
    ElseIf raceID == 0x1D810
        need = 1.72
    ElseIf raceID == 0x13746
        need = 2.90
    Else
        Return extent*2.90*scale/128.0
    EndIf
    ; NAM6/NAM4 roll a fresh natural size for each stock creature.
    ; Only exceptional scales move it off the advertised starting tier.
    If raceID == 0x4716C && scale >= 0.49999 && scale <= 1.15001
        Return need
    ElseIf raceID == 0x1D810 && scale >= 0.89999 && scale <= 1.20001
        Return need
    ElseIf raceID == 0x13746 && scale >= 0.90 && scale <= 1.10
        Return need
    EndIf
    Return need*scale
EndFunction

; Distance between a swept sphere and a capsule along the main body axis.
; Clamp a horizontal sweep first, then test the vertical interval at contact.
Bool Function BodyHit(Float sx, Float sy, Float sz, Float ex, Float ey, Float ez, Float x, Float y, Float z, Float halfWidth, Float height, Float rad)
    Float dx = ex-sx
    Float dy = ey-sy
    Float dz = ez-sz
    Float basex = x-sx
    Float basey = y-sy
    Float t = 0.0
    Float d2 = dx*dx+dy*dy
    If d2 > 0.001
        t = (basex*dx+basey*dy)/d2
    ElseIf Math.Abs(dz) > 0.01
        t = (z+height*0.5-sz)/dz
    EndIf
    If t < 0.0
        t = 0.0
    ElseIf t > 1.0
        t = 1.0
    EndIf
    Float ax = basex-dx*t
    Float ay = basey-dy*t
    Float az = sz+dz*t-z
    Float cap = halfWidth
    If cap > height*0.5
        cap = height*0.5
    EndIf
    If az < cap
        az -= cap
    ElseIf az > height-cap
        az -= height-cap
    Else
        az = 0.0
    EndIf
    Float touching = rad+halfWidth
    If ax*ax+ay*ay+az*az <= touching*touching
        Return true
    EndIf
    ; A descending ball can miss at the horizontal minimum and graze the
    ; upper cap just after it. The opposite holds for a rising ball.
    If az == 0.0 || Math.Abs(dz) < 0.0001
        Return false
    EndIf
    Float endcap = z+cap-sz
    If az > 0.0
        endcap = z+height-cap-sz
    EndIf
    t = (basex*dx+basey*dy+endcap*dz)/(d2+dz*dz)
    If t < 0.0
        t = 0.0
    ElseIf t > 1.0
        t = 1.0
    EndIf
    ax = basex-dx*t
    ay = basey-dy*t
    az = endcap-dz*t
    Return ax*ax+ay*ay+az*az <= touching*touching
EndFunction

; Detect actors independently of the scenery worker. Publish only complete
; receipts. ScanField remains the sole writer of the score ring.
; Store only moving samples. A later discovery pass can follow the turn actually
; driven instead of testing a chord across a building or using delivery-time yaw.
Function TraceRoll()
    Int n = traceHead%64
    If traceHead > 0
        Int prev = (traceHead-1)%64
        Float dx = rx-tracePosX[prev]
        Float dy = ry-tracePosY[prev]
        Float dz = rz-tracePosZ[prev]
        If dx*dx+dy*dy+dz*dz < 0.2
            Return
        EndIf
    EndIf
    tracePosX[n] = rx
    tracePosY[n] = ry
    tracePosZ[n] = rz
    traceWidth[n] = radius
    traceSize[n] = diameter
    traceFootX[n] = px
    traceFootY[n] = py
    traceFootZ[n] = pz
    tracePosW[n] = pathSample[18]
    tracePosI[n] = pathSample[19]
    tracePosJ[n] = pathSample[20]
    tracePosK[n] = pathSample[21]
    traceHead += 1
EndFunction

Float[] Function BodyFrame(Float x, Float y, Float z, Float wide, Float high, Float x0, Float y0, Float z0, Float x1, Float y1, Float z1)
    Int last = traceEnd
    If workActors && traceHead > last
        last = traceHead
    EndIf
    Int n = traceStart
    Float r = radius
    Float[] sample
    If last <= 0
        If BodyHit(x0,y0,z0,x1,y1,z1,x,y,z,wide,high,r)
            sample = new Float[7]
            sample[0] = x1
            sample[1] = y1
            sample[2] = z1
            sample[3] = pathSample[18]
            sample[4] = pathSample[19]
            sample[5] = pathSample[20]
            sample[6] = pathSample[21]
        EndIf
        Return sample
    EndIf
    If n < 1
        n = 1
    EndIf
    If n < traceHead-61
        n = traceHead-61
    EndIf
    While n <= last
        Int a = (n-1)%64
        Int b = n%64
        If n == last
            b = a
        EndIf
        Float sx = tracePosX[a]
        Float sy = tracePosY[a]
        Float sz = tracePosZ[a]
        Float ex = tracePosX[b]
        Float ey = tracePosY[b]
        Float ez = tracePosZ[b]
        If (ex-sx)*(ex-sx)+(ey-sy)*(ey-sy)+(ez-sz)*(ez-sz) > 16777216.0
            sx = ex
            sy = ey
            sz = ez
            a = b
        EndIf
        Float bodyBroad = r+wide
        If (sx >= x-bodyBroad || ex >= x-bodyBroad) && (sx <= x+bodyBroad || ex <= x+bodyBroad) && (sy >= y-bodyBroad || ey >= y-bodyBroad) && (sy <= y+bodyBroad || ey <= y+bodyBroad) && BodyHit(sx,sy,sz,ex,ey,ez,x,y,z,wide,high,r)
            Float t = 0.0
            If a != b && !BodyHit(sx,sy,sz,sx,sy,sz,x,y,z,wide,high,r)
                Float lo = 0.0
                t = 1.0
                Int k = 0
                While k < 7
                    Float m = (lo+t)*0.5
                    If BodyHit(sx,sy,sz,sx+(ex-sx)*m,sy+(ey-sy)*m,sz+(ez-sz)*m,x,y,z,wide,high,r)
                        t = m
                    Else
                        lo = m
                    EndIf
                    k += 1
                EndWhile
            EndIf
            sample = new Float[7]
            sample[0] = sx+(ex-sx)*t
            sample[1] = sy+(ey-sy)*t
            sample[2] = sz+(ez-sz)*t
            Float s = 1.0-t
            If tracePosW[a]*tracePosW[b]+tracePosI[a]*tracePosI[b]+tracePosJ[a]*tracePosJ[b]+tracePosK[a]*tracePosK[b] < 0
                t = -t
            EndIf
            Float w = s*tracePosW[a]+t*tracePosW[b]
            Float qx = s*tracePosI[a]+t*tracePosI[b]
            Float qy = s*tracePosJ[a]+t*tracePosJ[b]
            Float qz = s*tracePosK[a]+t*tracePosK[b]
            Float len = Math.Sqrt(w*w+qx*qx+qy*qy+qz*qz)
            If len > 0.0001
                sample[3] = w/len
                sample[4] = qx/len
                sample[5] = qy/len
                sample[6] = qz/len
            Else
                sample[3] = 1.0
            EndIf
            Return sample
        EndIf
        If n+1 >= last
            Return None
        EndIf
        n += 1
    EndWhile
    Return None
EndFunction

Function TestBody(Actor body, Int id, Float x0, Float y0, Float z0, Float x1, Float y1, Float z1)
    If !body || body == pilot || actorSources.Find(body) >= 0 || actorBodies.Find(body) >= 0 || actorLedger.HasForm(body)
        Return
    EndIf
    Float[] m = ScrapRollDrive.ReadBody(body,concealment)
    If !m
        Return
    EndIf
    actorCandidates += 1
    Float scale = m[0]
    Float w = m[1]
    Float d = m[2]
    Float h = m[3]
    Race species = body.GetRace()
    Int raceID = 0
    If species
        raceID = species.GetFormID()
    EndIf
    If w <= 0 || d <= 0 || h <= 0
        ; Dynamic and leveled bases may have zero-sized OBND records.
        w = 44.0
        d = 28.0
        h = 128.0
        If raceID == 0x4716C || raceID == 0x1D810
            w = 32.0
            d = 64.0
            h = 35.0
        EndIf
    EndIf
    Float extent = w
    If extent < d
        extent = d
    EndIf
    If extent < h
        extent = h
    EndIf
    Float need = BodyGate(raceID,extent,scale)
    lastNeed = need
    lastScale = scale
    lastRace = raceID
    bodyTest = 1
    If need > diameter + 0.00001
        Return
    EndIf
    Float x = m[4]
    Float y = m[5]
    Float z = m[6]
    Float width = (w+d)*scale*0.25
    Float tall = h*scale
    If m[7] > 0.5
        tall = width*1.2
        width = extent*scale*0.4
    EndIf
    bodyTest = 2
    Float[] sample = BodyFrame(x,y,z,width,tall,x0,y0,z0,x1,y1,z1)
    If !sample
        Return
    EndIf
    bodyTest = 3
    String title = body.GetDisplayName()
    If title == ""
        ActorBase base = body.GetLeveledActorBase()
        If base
            title = base.GetName()
        EndIf
        If title == "" && species
            title = species.GetName()
        EndIf
        If title == ""
            title = "Actor"
        EndIf
    EndIf
    Int sourceID = body.GetFormID()
    ActorBase shape = body.GetLeveledActorBase()
    If !shape
        shape = body.GetActorBase()
    EndIf
    If !shape
        Return
    EndIf
    Float facing = body.GetAngleZ()
    Bool crouching = body.IsSneaking()
    Bool armedNow = body.IsWeaponDrawn()
    If generation != id || phase != 6 || !AcceptingContacts() || (actorBack+1)%actorQueue.Length == actorFront
        Return
    EndIf
    Int index = 0
    While index < actorSources.Length && actorBases[actorNext]
        actorNext = (actorNext+1)%actorSources.Length
        index += 1
    EndWhile
    If index == actorSources.Length
        Return
    EndIf
    Int t = 0
    While t < grade && gates[t+1] <= need+0.00001
        t += 1
    EndWhile
    actorSizes[actorNext] = extent*scale
    actorFirstSize[actorNext] = diameter
    RecordBody(actorNext,x,y,z,tall,width,sample)
    actorBases[actorNext] = shape
    actorCrouch[actorNext] = crouching
    actorWeapon[actorNext] = armedNow
    bodyYaw[actorNext] = facing
    actorSources[actorNext] = body
    actorScales[actorNext] = scale
    actorGrades[actorNext] = t
    actorNames[actorNext] = title
    actorLast = sourceID
    actorQueue[actorBack] = actorNext+384
    actorBack = (actorBack+1)%actorQueue.Length
    actorNext = (actorNext+1)%actorSources.Length
    actorSeen += 1
    bodyTest = 4
EndFunction

; The generated lists include the eight neighboring exterior cells so actors
; on the other side of a grid seam are visible before the ball crosses it.
Int Function WorldActorKey(Int worldIndex, Float x, Float y)
    If worldIndex < 0 || worldIndex >= 254
        Return 0
    EndIf
    Int bx = Math.Floor(x/4096.0)
    Int by = Math.Floor(y/4096.0)
    If bx < -128 || bx > 127 || by < -128 || by > 127
        Return 0
    EndIf
    Return (worldIndex+1)*65536+(bx+128)*256+by+128
EndFunction

Int Function CellActorKey(Int cellIndex)
    If cellIndex < 0 || cellIndex >= 0xF000
        Return 0
    EndIf
    Return 0x1000+cellIndex
EndFunction

Function SearchActors(Int id)
    workActors = true
    Int worldIndex = -1
    Int cellIndex = -1
    FormList candidates
    If indoor && activeCell && actorCells
        cellIndex = actorCells.Find(activeCell)
    ElseIf activeWorld && actorWorlds
        worldIndex = actorWorlds.Find(activeWorld)
    EndIf
    actorArea = -1
    actorAreaCount = 0
    Float x0 = rx
    Float y0 = ry
    Float z0 = rz
    While id == generation && phase == 6 && mapLevel == 0
        Float x1 = rx
        Float y1 = ry
        Float z1 = rz
        Float extent = Math.Sqrt((x1-x0)*(x1-x0)+(y1-y0)*(y1-y0)+(z1-z0)*(z1-z0))
        Bool resetTrace = extent > 4096.0
        If resetTrace
            x0 = x1
            y0 = y1
            z0 = z1
            extent = 0.0
        EndIf
        If orb && !abort && !confirmExit
            traceStart = traceEnd
            traceEnd = traceHead
            If resetTrace
                traceStart = traceEnd
            EndIf
            Float search = radius+extent+160.0+80.0*diameter
            ; Some actors only advertise the keyword on their race.
            ObjectReference[] found
            Int queryKey = 0
            If yard && actorCatalog
                ; The isolated training floor has no placed actors.
                queryKey = 0x805
            ElseIf worldIndex >= 0
                queryKey = WorldActorKey(worldIndex,x1,y1)
            ElseIf cellIndex >= 0
                queryKey = CellActorKey(cellIndex)
            EndIf
            If queryKey != actorArea
                actorArea = queryKey
                actorAreaCount = 0
                candidates = None
                If queryKey > 0
                    candidates = SourceTable(queryKey)
                    actorAreaLoads += 1
                    If candidates
                        actorAreaCount = candidates.GetSize()
                    EndIf
                EndIf
            EndIf
            If candidates && actorAreaCount > 0
                found = orb.FindAllReferencesOfType(candidates,search)
            Else
                Int family = actorScans%3
                If family == 2
                    family = 4
                EndIf
                Form match = actorTypes.GetAt(family)
                found = orb.FindAllReferencesWithKeyword(match,search)
            EndIf
            ObjectReference[] primary = found
            Int n = 0
            If found
                actorQuery += found.Length
                While n < found.Length && id == generation && phase == 6 && (actorBack+1)%actorQueue.Length != actorFront
                    TestBody(found[n] as Actor,id,x0,y0,z0,x1,y1,z1)
                    n += 1
                EndWhile
            EndIf
            If ((yard && actorTemplates && actorScans%4 == 1) || (!yard && candidates && actorScans%3 == 1)) && id == generation && phase == 6
                If yard
                    found = orb.FindAllReferencesOfType(actorTemplates,search)
                Else
                    Int kind = (actorScans/3)%3
                    If kind == 2
                        kind = 4
                    EndIf
                    found = orb.FindAllReferencesWithKeyword(actorTypes.GetAt(kind),search)
                EndIf
                n = 0
                While found && n < found.Length && id == generation && phase == 6
                    If !primary || primary.Find(found[n]) < 0
                        TestBody(found[n] as Actor,id,x0,y0,z0,x1,y1,z1)
                    EndIf
                    n += 1
                EndWhile
            EndIf
            ; New races can lack all stock keywords. Sample a different
            ; leading-edge point each pass, then remember their bases.
            If id == generation && phase == 6 && actorScans%2 == 0
                Float side = (actorScans%6)*0.38-0.76
                Float ax = x1+radius*(stepX*0.64+side*stepY)
                Float ay = y1+radius*(stepY*0.64-side*stepX)
                Actor extra = Game.FindClosestActor(ax,ay,z1-radius,radius+64.0)
                If !extra || extra == pilot || actorScans%6 == 4
                    extra = Game.FindRandomActor(x1,y1,z1-radius,search)
                EndIf
                If extra && extra != pilot && actorBodies.Find(extra) < 0 && (!primary || primary.Find(extra) < 0) && (!found || found.Find(extra) < 0)
                    actorFallback += 1
                    Form foundBase = extra.GetBaseObject()
                    If foundBase && (!yard || !actorCatalog || !actorCatalog.HasForm(foundBase)) && !actorDiscoveries.HasForm(foundBase)
                        actorDiscoveries.AddForm(foundBase)
                    EndIf
                    TestBody(extra,id,x0,y0,z0,x1,y1,z1)
                EndIf
            EndIf
            If actorDiscoveries.GetSize() > 0 && id == generation && phase == 6
                found = orb.FindAllReferencesOfType(actorDiscoveries,search)
                n = 0
                While found && n < found.Length && id == generation && phase == 6
                    If !primary || primary.Find(found[n]) < 0
                        TestBody(found[n] as Actor,id,x0,y0,z0,x1,y1,z1)
                    EndIf
                    n += 1
                EndWhile
            EndIf
            actorScans += 1
        EndIf
        x0 = x1
        y0 = y1
        z0 = z1
        Utility.Wait(0.085)
    EndWhile
    workActors = false
EndFunction

Function ScanActors(Int id)
    If actorFront == actorBack || (nextIn+1)%inbox.Length == nextOut || !AcceptingContacts() || id != generation || phase != 6
        Return
    EndIf
    Int item = actorQueue[actorFront]
    actorFront = (actorFront+1)%actorQueue.Length
    actorTitle = actorNames[item%64]
    inbox[nextIn] = item
    inboxTitles[nextIn] = actorTitle
    nextIn = (nextIn+1)%inbox.Length
    acceptedHits += 1
    actorHits += 1
EndFunction

Function ScanField(Int id)
    workScan = true
    Float x0 = rx
    Float y0 = ry
    Float z0 = rz - radius
    Float spawnX = px
    Float spawnY = py
    Bool rolling = false
    Float shownX = -65536.0
    Float shownY = -65536.0
    Float shownR = 0.0
    Int changes = 0
    While id == generation && phase == 6
        ; The engine-side mover owns a shared, fixed-size sample. Reading this
        ; vector avoids four latent native calls per sweep on the quest stack.
        rx = pathSample[0]
        ry = pathSample[1]
        rz = pathSample[2]
        stepX = pathSample[3]
        stepY = pathSample[4]
        yaw = pathSample[5]
        pitch = pathSample[6]
        motionTicks = pathSample[7] as Int
        pz = pathSample[8]
        currentRise = pathSample[9]
        peakRise = pathSample[10]
        lagAngle = pathSample[11]
        maxDrift = pathSample[12]
        rollRate = pathSample[13]
        sideSpeed = pathSample[14]
        spinY = pathSample[16]
        spinZ = pathSample[17]
        px = pathSample[22]
        py = pathSample[23]
        If yard
            floorZ = 0
        ElseIf pz < floorZ || pz-floorZ < 20
            floorZ = pz
        ElseIf pz-floorZ < 96 && !pilot.GetAnimationVariableBool("bInJumpState")
            floorZ = pz
        EndIf
        Float x1 = rx
        Float y1 = ry
        Float z1 = pz + 0.6
        Float dx = x1-x0
        Float dy = y1-y0
        Float dz = z1-z0
        Float sq = dx*dx + dy*dy
        If mapLevel == 0 && (actorBridge > 0 || !yard)
            TraceRoll()
        EndIf
        If actorFront != actorBack && mapLevel == 0
            ScanActors(id)
        EndIf
        If lotResults
            ; No free block at the start, even if the ball overlaps a lot.
            If !rolling
                rolling = (px-spawnX)*(px-spawnX)+(py-spawnY)*(py-spawnY) > 16.0
            EndIf
            If rolling && (sq > 0.01 || fieldTicks % 8 == 0)
                ScanIndexed(id,x0,y0,dx,dy)
            EndIf
            If yardLod && fieldTicks % 3 == 0 && phase == 6 && generation == id
                Float gap = (shownX-x1)*(shownX-x1)+(shownY-y1)*(shownY-y1)
                If gap > 19600.0 || changes > 0 || radius-shownR > 10.0
                    changes = UpdateBuildings(id,x1,y1)
                    shownX = x1
                    shownY = y1
                    shownR = radius
                EndIf
            EndIf
        ElseIf nativeLots
            If sq > 0.01 || z0 != z1 || fieldTicks % 6 == 0
                ScanLots(id,x0,y0,dx,dy,sq)
            EndIf
            If yardLod && orb && fieldTicks % 3 == 0 && generation == id && phase == 6
                ScrapRollLod.Tick(yardLod,orb,radius)
            EndIf
        ElseIf (yard || mapLevel > 0 || (courseCount > 0 && grade < 5)) && (sq > 0.01 || z0 != z1 || fieldTicks % 6 == 0)
            Int n = 0
            While n < props.Length && phase == 6 && id == generation
                ObjectReference hit = props[n]
                If hit
                    Float qx = fx[n]-x0
                    Float qy = fy[n]-y0
                    Float k = 0.0
                    If sq > 0.01
                        k = (qx*dx + qy*dy)/sq
                        If k < 0
                            k = 0
                        ElseIf k > 1
                            k = 1
                        EndIf
                    EndIf
                    qx -= dx*k
                    qy -= dy*k
                    Float horiz = qx*qx+qy*qy
                    Float rad = radius + reach[n]
                    Float above = z0 + dz*k - fz[n]
                    Float limit = 19.0 + reach[n]*2.15 + 0.39*radius
                    If horiz <= rad*rad && above > -limit && above < limit
                        Int i = objects[n]
                        Int tier = TierOf(i)
                        Bool permitted = grade < gates.Length-1 || won || mapLevel != 3 || (tier == grade && !cityQueued)
                        If !yard && mapLevel == 0
                            Float center = reach[n]+3.0
                            Bool under = horiz <= center*center && above < 11.0 && above > -11.0
                            permitted = StarterGround() && hit.Is3DLoaded() && (under || pilot.HasDirectLOS(hit,"","") || orb.HasDirectLOS(hit,"",""))
                        EndIf
                        If permitted && tier <= grade && hit == props[n] && (nextIn+1)%inbox.Length != nextOut && AcceptingContacts() && generation == id && phase == 6
                            If tier == gates.Length-1
                                cityQueued = true
                            EndIf
                            ; Queue first. ReleaseArt and Disable may yield during a transfer.
                            inbox[nextIn] = i
                            nextIn = (nextIn + 1) % inbox.Length
                            acceptedHits += 1
                            props[n] = None
                            courseCount -= 1
                            ReleaseArt(hit,n,false)
                            hit.DisableNoWait(false)
                            hit.Delete()
                        EndIf
                    EndIf
                EndIf
                n += 1
            EndWhile
        EndIf
        If grade >= 8
            Landscape(id,x0,y0)
        EndIf
        x0 = x1
        y0 = y1
        z0 = z1
        fieldTicks += 1
        Utility.Wait(0.033)
    EndWhile
    workScan = false
EndFunction

; Keep real junk separate from course references. Never disable or delete a game form.
; Ordinary runs borrow loose references without giving the pilot items.
; Keep them separate from disposable starter clutter, even across F8 trips.
Bool Function BorrowLoose(ObjectReference loanRef, Int id)
    If !looseLedger || looseLedger.HasForm(loanRef) || generation != id || phase != 6 || abort
        Return false
    EndIf
    loanRef.Disable(false)
    If loanRef.IsDisabled() && generation == id && phase == 6 && !abort && AcceptingContacts()
        looseLedger.AddForm(loanRef)
        If looseLedger.HasForm(loanRef)
            borrowedLoose += 1
            Return true
        EndIf
    EndIf
    If loanRef.IsDisabled() && !loanRef.IsDeleted()
        loanRef.EnableNoWait(false)
    EndIf
    Return false
EndFunction

Function RestoreLoose()
    If !looseLedger || borrowedLoose < 1
        Return
    EndIf
    Int n = looseLedger.GetSize()
    While n > 0
        n -= 1
        ObjectReference loanRef = looseLedger.GetAt(n) as ObjectReference
        If loanRef && !loanRef.IsDeleted() && loanRef.IsDisabled()
            loanRef.EnableNoWait(false)
        EndIf
    EndWhile
    looseLedger.Revert()
    borrowedLoose = 0
EndFunction

; Size and visibility are checked in MatchLoose. This additional filter
; is only for individually screened, movable Commonwealth street references.
; No static, precombined or newly spawned object can enter through this list.
Int Function StreetPermit(ObjectReference r, Form sourceForm)
    If !r || !sourceForm || !streetBases || !streetBases.HasForm(sourceForm) || !libraryReady || yard || indoor || mapLevel != 0 || !activeWorld
        Return 0
    EndIf
    If activeWorld != Game.GetForm(0x3C) || r.GetWorldSpace() != activeWorld
        Return 0
    EndIf
    Int kind = ScrapRollData.StreetKind(r.GetFormID(),sourceForm.GetFormID())
    If kind < 1 || (kind == 2 && grade < 15) || r.IsDestroyed()
        Return 0
    EndIf
    If kind == 2 && r.GetCurrentDestructionStage() > 0
        Return 0
    EndIf
    Return kind
EndFunction

Int Function StreetRow(Form sourceForm, Float factor)
    If factor <= 0.0
        Return -1
    EndIf
    Int row = suppliedScene.Find(sourceForm)
    If row < 0
        Return -1
    EndIf
    row += totalJunk + totalGear
    Int item = GetRow(visualIndex.GetAt(row) as VisualEffect,row,factor)
    If item < 256 || sourceLabel[item-256] != sourceForm
        Return -1
    EndIf
    Return item
EndFunction

; The original visibility query can finish after the ball and the player
; are already past a pickup. Only a narrow, walkable line through its pivot
; can substitute for sight. Never substitute a chord through a turn, a floor
; change, a long discontinuity, or the ball's full collection radius.
Bool Function WalkedOver(ObjectReference r, Int first, Int stop, Float gap, Int idx, Float[] witness)
    If gap > 3.5 || stop < 2 || first < 0 || first >= stop-1 || yard || indoor || mapLevel != 0 || !activeWorld
        Return false
    EndIf
    If !traceFootX || !traceFootY || !traceFootZ || r.GetWorldSpace() != activeWorld
        Return false
    EndIf
    Float x
    Float y
    Float z
    If witness && witness[5] > 0
        x = witness[2]
        y = witness[3]
        z = witness[4]
    Else
        x = r.GetPositionX()
        y = r.GetPositionY()
        z = r.GetPositionZ()
    EndIf
    Float tolerance = 7.0 + 0.21*SpanOf(idx)
    If tolerance > 18.0
        tolerance = 18.0
    EndIf
    Float need = gates[TierOf(idx)]
    Int k = stop-2
    While k >= first && k >= traceHead-61
        Int a = k%64
        Int b = (k+1)%64
        Float dx = traceFootX[b]-traceFootX[a]
        Float dy = traceFootY[b]-traceFootY[a]
        Float dz = traceFootZ[b]-traceFootZ[a]
        Float length2 = dx*dx+dy*dy
        If length2 > 0.04 && length2 < 50176.0 && dz*dz < 2304.0 && traceSize[a]+0.00001 >= need
            Float ox = x-traceFootX[a]
            Float oy = y-traceFootY[a]
            Float u = (ox*dx+oy*dy)/length2
            If u < 0
                u = 0
            ElseIf u > 1
                u = 1
            EndIf
            ox -= u*dx
            oy -= u*dy
            Float level = z - (traceFootZ[a]+u*dz)
            If ox*ox+oy*oy <= tolerance*tolerance && level >= -10.0 && level <= 54.0
                Return true
            EndIf
        EndIf
        k -= 1
    EndWhile
    Return false
EndFunction

Int Function LooseIndex(ObjectReference r)
    Return ContactIndex(r,0,0,99999.0)
EndFunction

Int Function ContactIndex(ObjectReference r, Int first, Int stop, Float gap)
    If !r || r.IsDisabled() || r.IsDeleted()
        Return -1
    EndIf
    Return MatchLoose(r,r.GetBaseObject(),first,stop,gap,None,false)
EndFunction

; A search filters by form. Reuse the matched base, scale and contact point
; throughout that pass. Permissions are evaluated once, immediately before
; the reference can be handed over, even for a supplied contact trace.
Int Function MatchLoose(ObjectReference r, Form baseItem, Int first, Int stop, Float gap, Float[] witness, Bool streetOnly)
    If !baseItem || !r.Is3DLoaded() || (courseCount > 0 && props.Find(r,0) >= 0)
        Return -1
    EndIf
    If (libraryReady && forbidden.HasForm(r)) || (borrowedLoose > 0 && looseLedger.HasForm(r))
        Return -1
    EndIf
    Float factor = 1.0
    If libraryReady
        factor = r.GetScale()
    EndIf
    Int idx = -1
    Int kind = 0
    If streetOnly || (!witness && libraryReady && streetBases && streetBases.HasForm(baseItem))
        If grade < 3
            Return -1
        EndIf
        kind = StreetPermit(r,baseItem)
        If kind == 0
            Return -1
        EndIf
        idx = StreetRow(baseItem,factor)
    ElseIf safeList.HasForm(baseItem)
        idx = tags.Find(baseItem.GetFormID(),0)
        If idx < 0
            idx = tagsB.Find(baseItem.GetFormID(),0)
            If idx < 0
                Return -1
            EndIf
            idx += 128
        EndIf
    ElseIf libraryReady
        idx = FromInventory(baseItem,factor)
    EndIf
    If idx < 0 || TierOf(idx) > grade
        Return -1
    EndIf
    If witness && !WithinPass(idx,gap,witness)
        Return -1
    EndIf
    If libraryReady && SizeRequired(r,factor) > diameter + 0.0001
        missedSize += 1
        Return -1
    EndIf
    Bool onPath = WalkedOver(r,first,stop,gap,idx,witness)
    If !onPath && !pilot.HasDirectLOS(r,"","")
        ; A low pivot can be below the surface. Require both a return ray
        ; and a clear view from the ball when the walking line missed it.
        If !orb || !r.HasDirectLOS(pilot,"","Head") || !orb.HasDirectLOS(r,"","")
            deniedSight += 1
            Return -1
        EndIf
    EndIf
    If r.IsActivationBlocked() || r.GetContainer() || r.IsQuestItem() || r.GetActorOwner() || r.GetFactionOwner() || r.GetActorRefOwner()
        Return -1
    EndIf
    If onPath
        footContacts += 1
    EndIf
    If witness
        witness[6] = kind as Float
    EndIf
    Return idx
EndFunction


Int looseItem = -1
String looseLabel = ""
String processingLabel = ""
; Each filter has its own cursor in the movement trace. A slow native query
; can return after the pilot leaves a cluster. Search a bounded neighbourhood
; for that pass, then require an intersection with a real leg of the roll.
Float Function LooseWindow(Int first, Int stop)
    If stop < 2 || first >= stop-1
        Return 0.0
    EndIf
    Float x = rx
    Float y = ry
    Float z = rz
    Float widest = 0.0
    Int k = first
    While k < stop
        Int slot = k%64
        Float dx = x-tracePosX[slot]
        Float dy = y-tracePosY[slot]
        Float dz = z-tracePosZ[slot]
        Float d = dx*dx+dy*dy+dz*dz
        If d > widest
            widest = d
        EndIf
        k += 1
    EndWhile
    ; The query can lag by one complete filter cycle on a heavy exterior.
    ; A longer search window never enlarges the physical contact radius.
    If widest > 1638400.0
        Return 1280.0
    EndIf
    Return Math.Sqrt(widest)
EndFunction

; witness[0] is the diameter at contact, witness[1] the instantaneous gap.
; Never connect different worlds or test a line across a recent turn.
Float Function LooseGap(ObjectReference ref, Int first, Int stop, Float[] witness)
    Float direct = ref.GetDistance(orb)-radius
    witness[0] = diameter
    witness[1] = direct
    witness[5] = 0
    If direct <= 0 || stop < 2 || first >= stop-1 || !traceWidth || !traceSize
        Return direct
    EndIf
    Float x = ref.GetPositionX()
    Float y = ref.GetPositionY()
    Float z = ref.GetPositionZ()
    witness[2] = x
    witness[3] = y
    witness[4] = z
    witness[5] = 1
    Float best = direct
    If first < traceHead-61
        first = traceHead-61
    EndIf
    Int k = first
    While k < stop-1 && k >= traceHead-61
        Int a = k%64
        Int b = (k+1)%64
        Float dx = tracePosX[b]-tracePosX[a]
        Float dy = tracePosY[b]-tracePosY[a]
        Float dz = tracePosZ[b]-tracePosZ[a]
        Float len2 = dx*dx+dy*dy+dz*dz
        If len2 > 0.01 && len2 < 409600.0
            Float x0 = x-tracePosX[a]
            Float y0 = y-tracePosY[a]
            Float z0 = z-tracePosZ[a]
            Float f = (x0*dx+y0*dy+z0*dz)/len2
            If f < 0
                f = 0
            ElseIf f > 1
                f = 1
            EndIf
            x0 -= f*dx
            y0 -= f*dy
            z0 -= f*dz
            Float r = traceWidth[a]
            Float d2 = x0*x0+y0*y0+z0*z0
            If r > 0 && d2 < (r+best)*(r+best)
                Float gap = Math.Sqrt(d2)-r
                If gap < best
                    best = gap
                    witness[0] = traceSize[a]
                EndIf
            EndIf
        EndIf
        k += 1
    EndWhile
    Return best
EndFunction

Bool Function WithinPass(Int index, Float gap, Float[] witness)
    Float reachItem = 5.0+0.3*SpanOf(index)
    If witness[1] <= reachItem
        Return true
    EndIf
    Return gap <= reachItem && witness[0]+0.00001 >= gates[TierOf(index)]
EndFunction

Function Salvage(Int id)
    workLoot = true
    Int[] cursors = new Int[4]
    Float[] witness = new Float[7]
    Bool streets = libraryReady && streetBases && looseLedger && activeWorld && activeWorld == Game.GetForm(0x3C) && !yard && !indoor && mapLevel == 0
    While generation == id && phase == 6 && !yard && mapLevel == 0 && (live || looseLedger)
        If orb && looseItem < 0 && AcceptingContacts()
            FormList filter = safeList
            Int channels = 3
            If streets && grade >= 3
                channels = 4
            EndIf
            Float margin = 35.0
            Int channel = scans%channels
            If libraryReady && channel == 1
                filter = suppliedJunk
            ElseIf libraryReady && channel == 2
                filter = suppliedGear
            ElseIf streets && channel == 3
                filter = streetBases
                streetQueries += 1
                If grade >= 15
                    margin = 165.0
                Else
                    margin = 55.0
                EndIf
            EndIf
            Int prior = cursors[channel]
            Int stop = traceHead
            If prior < stop-24
                prior = stop-24
            EndIf
            Float window = LooseWindow(prior,stop)
            ObjectReference[] nearby = orb.FindAllReferencesOfType(filter,radius+margin+window)
            If stop > 0
                ; Keep the previous few legs while the pilot catches up with the ball.
                If stop >= 4 && prior < stop-4
                    cursors[channel] = stop-4
                ElseIf prior < stop-1
                    cursors[channel] = stop-1
                EndIf
            EndIf
            ; Move each list's eight-reference window forward on the next pass.
            ; An owned stack at the front must not hide everything behind it.
            Int first = 0
            If nearby && nearby.Length > 8
                Int cycle = scans
                If libraryReady
                    cycle = scans / channels
                EndIf
                first = (cycle * 8) % nearby.Length
            EndIf
            scans += 1
            Int n = 0
            While nearby && n < nearby.Length && n < 8 && phase == 6 && generation == id && looseItem < 0
                ObjectReference r = nearby[(first + n) % nearby.Length]
                Int index = -1
                Float gap = 99999.0
                Form item = None
                If r && !r.IsDisabled() && !r.IsDeleted()
                    Int last = traceHead
                    gap = LooseGap(r,prior,last,witness)
                    If gap <= margin
                        item = r.GetBaseObject()
                        index = MatchLoose(r,item,prior,last,gap,witness,streets && channel == 3)
                    EndIf
                EndIf
                If index >= 0
                    pastContact += 1
                    ; Capture the localized instance name while its placed reference still exists.
                    String label = r.GetDisplayName()
                    Bool captured = false
                    If generation == id && phase == 6 && !abort && AcceptingContacts() && !r.IsDeleted() && !r.IsDisabled() && !r.GetContainer() && r.GetBaseObject() == item
                        If streets && channel == 3
                            ; Even in Scavenge, never transfer an MSTT to inventory.
                            Int streetType = witness[6] as Int
                            If streetType > 0 && !r.IsDestroyed() && (streetType != 2 || r.GetCurrentDestructionStage() == 0) && r.Is3DLoaded()
                                captured = BorrowLoose(r,id)
                                If captured
                                    streetTaken += 1
                                    If streetType == 2
                                        vehiclesTaken += 1
                                    EndIf
                                EndIf
                            EndIf
                        ElseIf live
                            Int before = pilot.GetItemCount(item)
                            pilot.AddItem(r,1,true)
                            captured = pilot.GetItemCount(item) > before
                        Else
                            captured = BorrowLoose(r,id)
                        EndIf
                        If captured
                            earned += 1
                            If index >= 256
                                worldFound += 1
                            EndIf
                            If witness[1] > 5.0+0.3*SpanOf(index)
                                sweptLoose += 1
                            EndIf
                            looseLabel = label
                            looseItem = index
                        ElseIf !live || channel == 3
                            failedBorrow += 1
                        EndIf
                    EndIf
                EndIf
                n += 1
                ; Give Collect a chance to take the receipt before checking
                ; the next item in the same cluster, without replaying a hit.
                Int pendingTicks = 0
                While traceHead > 0 && looseItem >= 0 && n < nearby.Length && n < 8 && generation == id && phase == 6 && !abort && pendingTicks < 16
                    Utility.Wait(0.04)
                    pendingTicks += 1
                EndWhile
            EndWhile
        EndIf
        If live
            Utility.Wait(0.23)
        Else
            Utility.Wait(0.11)
        EndIf
    EndWhile
    workLoot = false
EndFunction

; Physical size and protrusion determine which pieces survive. Age breaks close ties.
Float Function Importance(Int idx)
    Return (SpanOf(idx) + gates[TierOf(idx)]*16.0) * (1.0 + 0.52*Longness(idx))
EndFunction

Int Function BurialStep(Int idx)
    Return WearStep(idx,-1)
EndFunction

Int Function WearStep(Int idx, Int pickedAt)
    Int t = TierOf(idx)
    Float lengthBias = Longness(idx)
    Float limit = gates[t] * (1.79 + 1.55*lengthBias)
    If idx >= 384
        ; A small animal just picked up by a bigger ball still gets a turn on screen.
        ; Below this scale, details disappear into the next layer of the shell.
        Float grace = actorFirstSize[idx%64]*1.45
        Float detail = gates[t]*4.9
        If grace > detail
            grace = detail
        EndIf
        If grace > limit
            limit = grace
        EndIf
    EndIf
    ; Stagger the first round props across 32 to 46 cm. Their pickup
    ; numbers survive a move. Long pieces keep their full lifetime.
    If t == 0 && pickedAt > 0 && lengthBias < 1.0
        limit += gates[0] * (((pickedAt*7)%11)*0.078) * (1.0-lengthBias)
    EndIf
    ; Map tiers can be more than twice as wide as the tier before.
    ; Keep the last skyline while the next tier's props come into view.
    If t >= 16 && t < gates.Length - 1
        Float handoff = gates[t+1] * (1.36 + 0.34*lengthBias)
        ; Equal models can dominate an entire block. Spread the retirement
        ; of mounted copies across the following size interval. Their original
        ; pickup numbers survive transfers. Every new offer still uses the
        ; same size and length checks as before.
        If pickedAt >= 0 && t + 2 < gates.Length
            Float handoffWidth = gates[t+2]-gates[t+1]
            Float earliest = gates[t+1] + handoffWidth * (0.56 + 0.19*lengthBias)
            If earliest > handoff
                handoff = earliest
            EndIf
            If limit > handoff
                handoff = limit
            EndIf
            ; Apply the offset after the normal shape minimum. Very long
            ; miniatures otherwise share a single, later cutoff again.
            handoff += handoffWidth * (((pickedAt*7)%11)*0.055)
        EndIf
        If handoff > limit
            limit = handoff
        EndIf
    EndIf
    If diameter > limit
        Return 3
    ElseIf diameter > limit*0.93
        Return 2
    ElseIf diameter > limit*0.81
        Return 1
    EndIf
    Return 0
EndFunction

Bool Function Retired(Int idx)
    Return BurialStep(idx) == 3
EndFunction

Int Function CitySlot()
    ; Put the unique city on the visible side. Take the inverse rotation of
    ; the vector toward and above the pilot in the moving ball's local frame.
    If !pathSample
        Return 0
    EndIf
    Float w = pathSample[18]
    Float x = pathSample[19]
    Float y = pathSample[20]
    Float z = pathSample[21]
    If w == 0 && x == 0 && y == 0 && z == 0
        Return 0
    EndIf
    Float u = -0.82*stepX
    Float v = -0.82*stepY
    Float h = 0.57
    Float a = (1.0-2.0*(y*y+z*z))*u + 2.0*((x*y+w*z)*v+(x*z-w*y)*h)
    Float b = (1.0-2.0*(x*x+z*z))*v + 2.0*((x*y-w*z)*u+(y*z+w*x)*h)
    Float c = (1.0-2.0*(x*x+y*y))*h + 2.0*((x*z+w*y)*u+(y*z-w*x)*v)
    Int n = 0
    Int result = 0
    Float highest = -2.0
    While n < kept.Length
        Float score = socketsX[n]*a+socketsY[n]*b+socketsZ[n]*c
        If kept[n] < 0
            score += 0.025
        EndIf
        If score > highest
            highest = score
            result = n
        EndIf
        n += 1
    EndWhile
    Return result
EndFunction

Int Function PickSlot(Int incoming)
    If incoming == boundaries[gates.Length-1]
        Return CitySlot()
    EndIf
    Int t = TierOf(incoming)
    ; Delayed mounts use the same lifetime as immediate ones, even after
    ; several pickups have been credited in one sweep.
    If t == 0 && incoming == processingItem && processingAt > 0
        If WearStep(incoming,processingAt) == 3
            Return -1
        EndIf
    ElseIf Retired(incoming)
        Return -1
    EndIf
    Int n = 0
    Int best = -1
    Float weakest = 0.0
    Float offered = Importance(incoming)
    Float raw = SpanOf(incoming)
    While n < kept.Length
        Int old = kept[n]
        If old < 0
            Return n
        EndIf
        If WearStep(old,age[n]) == 3
            Return n
        EndIf
        Float rank = Importance(old)
        If t >= TierOf(old) && raw*1.12 >= SpanOf(old) && offered*1.08 >= rank
            Float weight = rank
            If collected-age[n] > 12
                weight *= 0.91
            EndIf
            If best < 0 || weight < weakest || (weight == weakest && age[n] < age[best])
                weakest = weight
                best = n
            EndIf
        EndIf
        n += 1
    EndWhile
    Return best
EndFunction

Int Function MountType(Int idx)
    If idx >= 256
        Return axisNumber[idx-256]
    EndIf
    If idx >= 128
        Return mountsB[idx-128]
    EndIf
    Return mounts[idx]
EndFunction

Float Function ItemTip(Int idx)
    If idx >= 256
        Return tipHeight[idx-256]
    EndIf
    If idx >= 128
        Return tipsB[idx-128]
    EndIf
    Return tips[idx]
EndFunction

Function DropMount(Int slot)
    lever[slot] = 0
    sizeOnPin[slot] = 0
    firstReach[slot] = 0
    pieces[slot] = None
    shellPins[slot] = None
    If kept[slot] >= 0
        If kept[slot] >= 384
            ReleaseBody(kept[slot],true)
        EndIf
        kept[slot] = -1
        shellCount -= 1
        sunk += 1
    EndIf
    If abort
        cancelledMounts += 1
    Else
        lost += 1
    EndIf
EndFunction

Function Mount(Int slot, Int item)
    If !orb || !pivotRoot || item < 0
        DropMount(slot)
        Return
    EndIf
    Form visual = shellPins[slot]
    VisualEffect effect
    ; Lot pins are complete custom STATs in stage units. Seat their bases
    ; at the same tangent sockets used by the other relief miniatures.
    Int kind = 7
    If item >= 384
        visual = pinCarrier
        kind = 0
    ElseIf !visual
        visual = DisplayModel(item)
        effect = Projection(item,visual)
        If effect
            visual = pinCarrier
        EndIf
        kind = MountType(item)
    EndIf
    String pin = "SRPin"
    If kind > 0
        pin += kind + "_"
    EndIf
    lever[slot] = 0
    ObjectReference child
    If item >= 384
        child = SeatBody(item)
    Else
        child = pivotRoot.PlaceAtNode(pin+slot,visual,1,false,false,true,false)
    EndIf
    If child
        Float art = sizeOnPin[slot]
        Float tipUnits
        Float unitScale = 1.0
        Float width = 0.0
        If item >= 384
            tipUnits = SpanOf(item)
        ElseIf shellPins[slot]
            tipUnits = child.GetHeight()
            If art <= 0
                width = child.GetWidth()
                Float depth = child.GetLength()
                If depth > width
                    width = depth
                EndIf
            EndIf
        Else
            Float factor = MapScale()
            tipUnits = ItemTip(item)*factor
            unitScale = ScaleOf(item)*factor
        EndIf
        If art <= 0
            art = 1.0
            Float cap = radius*(1.0+limits[kind]-pivots[kind])
            If item >= 384
                ; Leave feet at the surface. Do not bury short creatures.
                cap = radius*1.04
            EndIf
            If tipUnits > cap
                art = cap/tipUnits
            EndIf
            If width*art > radius*0.57
                art = radius*0.57/width
            EndIf
            firstReach[slot] = (tipUnits*art)/radius
        ElseIf firstReach[slot] > 0.0 && tipUnits > 0.0
            ; Remount at the same fraction of the growing parent.
            Float mountTip = firstReach[slot]
            If burial[slot] > 0
                ; Shrink the part above the surface so the tip stays visible.
                Float tipSeat = 1.02 - pivots[kind]
                Float tipGuard = (mountTip-tipSeat)*0.35
                If tipGuard > 0.06
                    tipGuard = 0.06
                EndIf
                If tipGuard > 0.0
                    tipSeat += tipGuard
                Else
                    tipSeat = 0.0
                EndIf
                Float shrinkFactor = 0.66
                If burial[slot] == 2
                    shrinkFactor = 0.29
                EndIf
                mountTip = tipSeat+(mountTip-tipSeat)*shrinkFactor
            EndIf
            art = (mountTip*radius)/tipUnits
        EndIf
        sizeOnPin[slot] = art
        Float mul = unitScale*art
        ; AttachTo inherits the change in parent scale since the center lock.
        ; Sample scale before attaching, as later SetScale calls have no effect.
        Float relative = mul*(pivotRadius/radius)
        If relative < 0.01
            relative = 0.01
        EndIf
        If relative != 1.0
            child.SetScale(relative)
        EndIf
        child.AttachTo(orb)
        If item >= 384
            ConfirmBody(item)
        ElseIf effect
            If !ProjectOn(effect,child)
                Destroy(child)
                DropMount(slot)
                Return
            EndIf
            heldEffects[slot] = effect
        EndIf
        pieces[slot] = child
        original[slot] = mul
        radOffset[slot] = pivots[kind]
        ; Children inherit the changing parent scale. Store the tip length
        ; as a fraction of the radius at the instant of attachment.
        If item >= 384
            Int ix = item%64
            socketsX[slot] = normalU[ix]
            socketsY[slot] = normalV[ix]
            socketsZ[slot] = normalH[ix]
            radOffset[slot] = 1.0
            Float rise = bodyRise[ix]
            If burial[slot] == 1
                rise *= 0.66
            ElseIf burial[slot] == 2
                rise *= 0.29
            EndIf
            lever[slot] = rise
        Else
            lever[slot] = (tipUnits*art)/radius
        EndIf
    ElseIf item < 384
        DropMount(slot)
    Else
        ; A streaming delay must not discard a confirmed contact.
        pieces[slot] = None
    EndIf
EndFunction

Function AttachItem(Int idx)
    Int slot = PickSlot(idx)
    If slot < 0
        If idx >= 384
            ReleaseBody(idx,true)
        EndIf
        sunk += 1
        Return
    EndIf
    If kept[slot] >= 0
        ReleaseArt(pieces[slot],slot,true)
        If kept[slot] >= 384
            ReleaseBody(kept[slot],true)
        EndIf
        Destroy(pieces[slot])
        pieces[slot] = None
        sunk += 1
    Else
        shellCount += 1
    EndIf
    sizeOnPin[slot] = 0
    firstReach[slot] = 0
    burial[slot] = 0
    kept[slot] = idx
    shellPins[slot] = processingPin
    If processingAt > 0 && idx == processingItem
        age[slot] = processingAt
    Else
        age[slot] = collected
    EndIf
    Mount(slot,idx)
EndFunction

; Only the collection worker writes a live score. A ring entry can earn its
; points while an older contact is waiting for a scene node. Keep its original
; number on the entry until that particular object is ready to attach.
Bool Function Grow(Int i)
    Return AdvanceScore(i,0)
EndFunction

; An accepted area keeps its source in the queue through F8. The next
; diameter is one geometric step toward this board's cap, with the last
; actual pickup landing on the gate exactly. Detours never shrink a ball.
Float Function DistrictGrowth(Int board)
    Int left = boardGoals[board]-boardTaken[board]
    If left <= 0
        Return diameter
    EndIf
    boardTaken[board] += 1
    If activeBoard == board
        boardProgress = boardTaken[board]
    EndIf
    Float goal = 650.0
    If board == 2 || board == 5 || board == 7
        goal = 16000.0
    EndIf
    If diameter >= goal
        Return diameter
    ElseIf left == 1
        Return goal
    EndIf
    Return diameter*Math.Pow(goal/diameter,1.0/left)
EndFunction

Bool Function AdvanceScore(Int i, Int board)
    Int t = TierOf(i)
    Int finalGrade = gates.Length - 1
    If t > grade || t < 0 || (t == finalGrade && (mapLevel != 3 || won || diameter < gates[finalGrade]))
        wrong += 1
        Return false
    EndIf
    Float d
    If board > 0 && boardGoals && boardGoals[board] > 0
        d = DistrictGrowth(board)
        volume = d*d*d
    Else
        volume += gains[t]
        d = Math.Pow(volume,0.33333334)
    EndIf
    collected += 1
    If t == finalGrade
        won = true
    EndIf
    If d < diameter
        d = diameter
    EndIf
    While grade < finalGrade && d >= gates[grade+1] - 0.000005
        grade += 1
        If d < gates[grade]
            d = gates[grade]
            volume = d*d*d
        EndIf
    EndWhile
    diameter = d
    radius = 34.995625*CourseDiameter(d)
    If grade < finalGrade
        progress = (d-gates[grade])/(gates[grade+1]-gates[grade])
    Else
        progress = 1
    EndIf
    Return true
EndFunction

Function ShowGrowth(Int i, Int priorGrade, Bool inPlay, Bool fromLot)
    If inPlay
        If posed && !raised && diameter >= 0.36
            Push()
        Else
            FitGrip()
        EndIf
    EndIf
    ; A localized form name may take several frames on a busy exterior cell.
    ; Publish count and name together after the last contact in the group.
    String nextName = processingLabel
    If i >= 384 && nextName == ""
        nextName = "Actor"
    EndIf
    If nextName == ""
        Int tag = TagOf(i)
        If tag > 0 || (i >= 256 && tag != 0)
            Form refName = Game.GetForm(tag)
            If refName
                nextName = refName.GetName()
            EndIf
        EndIf
        If nextName == ""
            String label = "Scenery"
            If i >= 256
                label = classNames[category[i-256]]
            EndIf
            nextName = ScrapRollLabels.Resolve(tag,label)
        EndIf
    EndIf
    pickup = nextName
    lastWasLot = fromLot
    If inPlay
        If i == boundaries[gates.Length-1]
            Hint("Boston collected!")
        ElseIf grade > priorGrade && grade == gates.Length-1
            If mapLevel == 3
                Hint("Boston is on the gold ring!")
            Else
                Hint("F8   Resume map for Boston")
            EndIf
        EndIf
        If orb
            orb.SetScale(radius/64.0)
        EndIf
    EndIf
    updates = collected
EndFunction

Function ScoreItem(Int i)
    Int priorGrade = grade
    If AdvanceScore(i,processingBoard)
        ShowGrowth(i,priorGrade,true,processingPin != None)
    EndIf
EndFunction

; With four or more contacts waiting, count the batch before the next mount.
; Read a fixed snapshot and keep all model IDs reserved in the original ring.
; Boston keeps its own turn so that its mount precedes the Free Play result.
Function CreditWaiting(Int id)
    Int until = nextIn
    Int slot = nextOut
    Int size = inbox.Length
    If credit[(until+size-1)%size] > 0
        Return
    EndIf
    If (until-slot+size)%size < 4
        If actorSeen == 0 || mapLevel != 0
            Return
        EndIf
        Int check = slot
        While check != until && inbox[check] < 384
            check = (check+1)%size
        EndWhile
        If check == until
            Return
        EndIf
    EndIf
    Int priorGrade = grade
    Int latest = -1
    Bool fromLot = false
    While slot != until && generation == id && phase == 6
        If credit[slot] == 0
            Int candidate = inbox[slot]
            If candidate < 0 || candidate == boundaries[gates.Length-1]
                slot = until
            ElseIf AdvanceScore(candidate,inboxBoards[slot])
                credit[slot] = collected
                earlyCredits += 1
                latest = candidate
                processingLabel = inboxTitles[slot]
                fromLot = inboxPins[slot] != None
            Else
                slot = until
            EndIf
        EndIf
        If slot != until
            slot = (slot+1)%size
        EndIf
    EndWhile
    If latest >= 0
        ShowGrowth(latest,priorGrade,true,fromLot)
        processingLabel = ""
    EndIf
EndFunction

; The timer and manual finish first close admission and stop the workers.
; Count contacts the sweep has already accepted, including the wrapped part
; of the queue. A pending visual can never award its pickup a second time.
Function SettleScore()
    Int priorGrade = grade
    Int latest = -1
    Bool fromLot = false
    If processingItem >= 0
        sunk += 1
        processingItem = -1
    EndIf
    processingAt = 0
    processingPin = None
    processingLabel = ""
    If looseItem >= 0
        If Grow(looseItem)
            resultCredits += 1
            sunk += 1
            latest = looseItem
            processingLabel = looseLabel
        EndIf
        looseItem = -1
        looseLabel = ""
    EndIf
    Int until = nextIn
    While nextOut != until
        Int item = inbox[nextOut]
        If credit[nextOut] > 0
            sunk += 1
        ElseIf won && item == boundaries[gates.Length-1]
            ignoredCities += 1
        ElseIf item >= 0
            If AdvanceScore(item,inboxBoards[nextOut])
                resultCredits += 1
                sunk += 1
                latest = item
                processingLabel = inboxTitles[nextOut]
                fromLot = inboxPins[nextOut] != None
            EndIf
        EndIf
        credit[nextOut] = 0
        inbox[nextOut] = -1
        inboxPins[nextOut] = None
        inboxBoards[nextOut] = 0
        inboxTitles[nextOut] = ""
        nextOut = (nextOut+1)%inbox.Length
    EndWhile
    If latest >= 0
        ShowGrowth(latest,priorGrade,false,fromLot)
    EndIf
    processingLabel = ""
EndFunction

Bool Function AcceptingContacts()
    If finishQueued || confirmExit
        Return false
    EndIf
    If timed
        ; Between two clock updates, a late sweep must not score past zero.
        Float now = Utility.GetCurrentRealTime()
        Return elapsed + (now-stamp) < 180.0 && !finishQueued && !confirmExit
    EndIf
    Return true
EndFunction

; Scoring is serialized, but placement, sweep and movement run independently.
; CreditWaiting keeps the real collection order. Change only which already-paid
; model gets drawn first, carrying every field of its receipt with it.
Function PreferActor()
    If actorSeen == 0 || credit[nextOut] <= 0 || inbox[nextOut] >= 384
        Return
    EndIf
    Int last = nextIn
    Int p = (nextOut+1)%inbox.Length
    While p != last && credit[p] > 0
        If inbox[p] >= 384
            Int oldItem = inbox[nextOut]
            Int oldOrder = credit[nextOut]
            String oldTitle = inboxTitles[nextOut]
            Form oldPin = inboxPins[nextOut]
            Int oldBoard = inboxBoards[nextOut]
            inbox[nextOut] = inbox[p]
            credit[nextOut] = credit[p]
            inboxTitles[nextOut] = inboxTitles[p]
            inboxPins[nextOut] = inboxPins[p]
            inboxBoards[nextOut] = inboxBoards[p]
            inbox[p] = oldItem
            credit[p] = oldOrder
            inboxTitles[p] = oldTitle
            inboxPins[p] = oldPin
            inboxBoards[p] = oldBoard
            Return
        EndIf
        p = (p+1)%inbox.Length
    EndWhile
EndFunction

Function Collect(Int id)
    workAttach = true
    While phase == 6 && id == generation
        ; A scored contact that was interrupted while waiting for the
        ; surface needs only its visual mount in the new cell.
        If processingItem < 0 && !finishQueued
            processingLabel = ""
            processingPin = None
            processingBoard = 0
            processingAt = 0
            If looseItem >= 0
                processingItem = looseItem
                processingLabel = looseLabel
                looseLabel = ""
                looseItem = -1
            ElseIf nextOut != nextIn
                If (nextOut+1)%inbox.Length != nextIn
                    CreditWaiting(id)
                    If actorSeen > 0 && mapLevel == 0
                        PreferActor()
                    EndIf
                EndIf
                If phase == 6 && generation == id && !finishQueued
                    processingItem = inbox[nextOut]
                    processingAt = credit[nextOut]
                    processingPin = inboxPins[nextOut]
                    processingBoard = inboxBoards[nextOut]
                    inboxBoards[nextOut] = 0
                    processingLabel = inboxTitles[nextOut]
                    inboxPins[nextOut] = None
                    inboxTitles[nextOut] = ""
                    credit[nextOut] = 0
                    inbox[nextOut] = -1
                    nextOut = (nextOut+1)%inbox.Length
                EndIf
            EndIf
            If processingItem >= 0 && won && TierOf(processingItem) == gates.Length-1
                ; A second city can be waiting in the queue during Time Attack.
                ignoredCities += 1
                processingItem = -1
            EndIf
            If processingItem >= 0 && processingAt == 0
                ScoreItem(processingItem)
                processingAt = collected
                processingLabel = ""
            EndIf
        EndIf
        Int item = processingItem
        If item >= 0
            While rendering && generation == id && phase == 6
                Utility.Wait(0.025)
            EndWhile
            If generation == id && phase == 6
                refreshing = true
                If !pivotRoot || !pivotRoot.Is3DLoaded()
                    BuildOrb()
                ElseIf style != MaterialId()
                    ChangeSkin(MaterialId())
                EndIf
                If generation == id && phase == 6 && !abort
                    AttachItem(item)
                    processingItem = -1
                    processingPin = None
                    processingAt = 0
                EndIf
                refreshing = false
                If won && !timed && generation == id && phase == 6
                    finishQueued = true
                    Utility.Wait(0.75)
                EndIf
            EndIf
        Else
            Utility.Wait(0.025)
        EndIf
    EndWhile
    workAttach = false
EndFunction

; Retire at most one visible piece per pass. A child inherits its parent's
; scale on attachment. SetScale after attachment changes the stored value but
; leaves the rendered mesh untouched, so replace only the affected child.
; A dynamic actor's 3D can unload when its original cell streams out.
; Repair a single occupied pin without advancing the score or replacing its pose.
Function RetainBody(Int slot, Int id)
    Int item = kept[slot]
    If item < 384 || phase != 6 || id != generation || abort || refreshing || rendering
        Return
    EndIf
    Int ix = item%64
    Actor model = actorBodies[ix]
    ObjectReference bodyPin = pieces[slot]
    If model && bodyPin && model.Is3DLoaded() && bodyPin.Is3DLoaded()
        Return
    EndIf
    If !actorBases[ix] || kept[slot] != item || phase != 6 || id != generation || abort || refreshing || rendering || !orb || !pivotRoot
        Return
    EndIf
    rendering = true
    actorRetries += 1
    ReleaseArt(bodyPin,slot,true)
    Destroy(bodyPin)
    pieces[slot] = None
    If generation == id && phase == 6 && !abort
        Mount(slot,item)
    EndIf
    rendering = false
EndFunction

Function Surface(Int id)
    workScene = true
    Int n = 0
    Int seen = -1
    Int watch = 0
    Int cadence = 0
    While generation == id && phase == 6
        Int inspected = 0
        Int revision = updates
        While seen != revision && inspected < kept.Length && !refreshing && id == generation && phase == 6
            Int i = kept[n]
            Int target = 0
            If i >= 0
                target = WearStep(i,age[n])
            EndIf
            If i >= 0 && target > burial[n] && !refreshing && id == generation && phase == 6
                rendering = true
                ObjectReference child = pieces[n]
                lever[n] = 0.0
                ReleaseArt(child,n,true)
                Destroy(child)
                pieces[n] = None
                If target == 3
                    If kept[n] >= 384
                        ReleaseBody(kept[n],true)
                    EndIf
                    kept[n] = -1
                    shellPins[n] = None
                    sunk += 1
                    shellCount -= 1
                Else
                    ; Recompute from the original tip on every remount.
                    burial[n] = target
                    If !abort && generation == id && phase == 6
                        Mount(n,i)
                        If pieces[n]
                            reduced += 1
                        EndIf
                    EndIf
                EndIf
                rendering = false
                inspected = kept.Length
                seen = -1
            Else
                inspected += 1
                If inspected == kept.Length
                    seen = revision
                EndIf
            EndIf
            n = (n+1)%kept.Length
        EndWhile
        If actorSeen > 0 && mapLevel == 0 && !refreshing && !abort
            cadence += 1
            If cadence >= 3
                cadence = 0
                Int walked = 0
                While walked < kept.Length && kept[watch] < 384
                    watch = (watch+1)%kept.Length
                    walked += 1
                EndWhile
                If walked < kept.Length
                    RetainBody(watch,id)
                    watch = (watch+1)%kept.Length
                EndIf
            EndIf
        EndIf
        Utility.Wait(0.15)
    EndWhile
    rendering = false
    workScene = false
EndFunction

ObjectReference home
Cell homeInterior
WorldSpace homeWorld
Bool closing
Bool shuttingDown
Function RememberHome()
    If !home
        Cell here = pilot.GetParentCell()
        If !here || !here.IsAttached()
            Return
        EndIf
        homeWorld = pilot.GetWorldSpace()
        If here.IsInterior()
            homeInterior = here
        Else
            homeInterior = None
        EndIf
        home = pilot.PlaceAtMe(Game.GetForm(0x34),1,true,false,true)
        If home
            home.SetPosition(pilot.GetPositionX(),pilot.GetPositionY(),pilot.GetPositionZ())
            home.SetAngle(0,0,pilot.GetAngleZ())
        EndIf
    EndIf
EndFunction

Bool Function ReturnHome()
    If !home || home.IsDeleted() || !pilot || pilot.IsDead()
        Return false
    EndIf
    ; Do not strand a returning player just because a short scene is
    ; finishing. Never interrupt a scene or wait indefinitely for one.
    Int sceneWait = 0
    While pilot.IsInScene() && sceneWait < 25 && !shuttingDown
        Utility.Wait(0.10)
        sceneWait += 1
    EndWhile
    If pilot.IsInScene() || pilot.IsDead() || home.IsDeleted()
        Return false
    EndIf
    Float x = home.GetPositionX()
    Float y = home.GetPositionY()
    Float z = home.GetPositionZ()
    ; Even opposite ends of Scrap Yard belong to the same loaded room.
    ; Keep the distance guard outside, where adjacent grids can be streaming.
    Cell destination = home.GetParentCell()
    If destination && destination == pilot.GetParentCell() && destination.IsAttached() && (destination == homeInterior || home.GetDistance(pilot) < 3500)
        pilot.SetPosition(x,y,z+4)
        pilot.SetAngle(0,0,home.GetAngleZ())
    Else
        pilot.MoveTo(home,0,0,5,true)
    EndIf
    ; Exterior and town coordinates can overlap. Do not release the marker
    ; on a fixed delay while the correct world or room is still loading.
    Int attempt = 0
    While attempt < 45
        If ScrapRollRoutes.Landed(pilot,homeWorld,homeInterior,x,y,z)
            Return true
        EndIf
        Utility.Wait(0.10)
        attempt += 1
    EndWhile
    Return false
EndFunction

Form Function DisplayModel(Int item)
    If item >= 256
        Return pinCarrier
    EndIf
    Return models.GetAt(item)
EndFunction

VisualEffect Function Projection(Int item, Form model)
    ; Own course art already contains no rigid bodies. Stock meshes run as
    ; reference effects on a collisionless scene node so they cannot shove the pilot.
    If item >= 256
        Return projectionTable[item-256]
    EndIf
    ; Strip the load index, including high slots whose FormIDs are signed.
    If model && displayEffects && pinCarrier && Math.LogicalAnd(model.GetFormID(), 0x00FFFFFF) >= 0x900
        Return displayEffects.GetAt(item) as VisualEffect
    EndIf
    Return None
EndFunction

Bool Function ProjectOn(VisualEffect art, ObjectReference dest)
    Int waitTicks = 0
    While !dest.Is3DLoaded() && waitTicks < 8 && !abort
        Utility.Wait(0.025)
        waitTicks += 1
    EndWhile
    If abort
        Return false
    EndIf
    If waitTicks >= 8
        fxFailed += 1
        Return false
    EndIf
    art.Play(dest,-1.0,None)
    activeEffects += 1
    fxPlaced += 1
    Return true
EndFunction

Function ReleaseArt(ObjectReference dest, Int slot, Bool attached)
    VisualEffect art
    If attached
        If kept[slot] >= 384
            lever[slot] = 0
            socketsX[slot] = stockX[slot]
            socketsY[slot] = stockY[slot]
            socketsZ[slot] = stockZ[slot]
            ReleaseBody(kept[slot],false)
        EndIf
        art = heldEffects[slot]
        heldEffects[slot] = None
    Else
        art = propEffects[slot]
        propEffects[slot] = None
    EndIf
    If art && dest
        art.Stop(dest)
        activeEffects -= 1
    EndIf
EndFunction

Function Destroy(ObjectReference obj)
    If obj
        obj.DisableNoWait(false)
        obj.Delete()
    EndIf
EndFunction

Function PauseWorkers()
    ; An inactive wheel makes the driver follow the camera. Halt the old
    ; driver first so looking around cannot roll the pile as the route closes.
    If drive
        drive.Halt()
    ElseIf orb
        orb.StopTranslation()
    EndIf
    DisableSteering()
    generation += 1
    emergency = false
    Int n = 2
    While n <= 13
        CancelTimer(n)
        n += 1
    EndWhile
    n = 0
    While (workScan || workActors || workMotion || workAttach || workProps || workLoot || workScene || workHUD || workView) && n < 70
        Utility.Wait(0.05)
        n += 1
    EndWhile
    rendering = false
    refreshing = false
EndFunction

Function ClearField(Bool forget)
    CloseLots(forget)
    RestoreLandscape()
    If forget
        RestoreLoose()
    EndIf
    Int i = 0
    If props
        While i < props.Length
            If props[i]
                ReleaseArt(props[i],i,false)
                Destroy(props[i])
                props[i] = None
            EndIf
            i += 1
        EndWhile
    EndIf
    courseCount = 0
    If forget
        ResetPending()
    EndIf
    i = 0
    If orb
        orb.DisableNoWait(false)
    EndIf
    If pieces
        While i < pieces.Length
            If pieces[i]
                ReleaseArt(pieces[i],i,true)
                Destroy(pieces[i])
                pieces[i] = None
            EndIf
            If forget
                kept[i] = -1
                shellPins[i] = None
            EndIf
            i += 1
        EndWhile
    EndIf
    drive = None
    Destroy(skinLayer)
    skinLayer = None
    If radOffset
        radOffset[20] = 0.0
    EndIf
    Destroy(originLock)
    originLock = None
    Destroy(pivotRoot)
    pivotRoot = None
    pivotRadius = 0.0
    If orb
        orb.Delete()
        orb = None
    EndIf
    If actorBridge > 0
        ClearActors(forget)
    EndIf
    If forget
        shellCount = 0
    EndIf
    style = -1
EndFunction

Function StopAll()
    If closing
        Return
    EndIf
    closing = true
    pendingChoice = 0
    confirmExit = false
    busy = true
    abort = true
    phase = 10
    EndCover(false)
    PauseWorkers()
    HideDisplay()
    Destroy(beacon)
    beacon = None
    ClearField(true)
    If changed
        ; Do not stream a tightly enclosed destination through a map-scale camera.
        ResetCamera()
    EndIf
    Bool missedHome = false
    If home
        If changed && !returningToMenu
            missedHome = !ReturnHome()
            If !missedHome && !shuttingDown
                missedHome = !WaitForView(true,true)
            EndIf
        EndIf
        Destroy(home)
        home = None
    EndIf
    homeInterior = None
    homeWorld = None
    RestoreLandscape()
    LeaveArcade()
    If missedHome && !pilot.IsDead()
        Debug.Notification("Run ended. Could not confirm the return point.")
    EndIf
    finishQueued = false
    mapLevel = 0
    visitedMap = 0
    phase = 0
    busy = false
    abort = false
    closing = false
    If !shuttingDown && !returningToMenu
        Bind()
        If !vaultSeen
            StartTimer(2.0,1)
        EndIf
    EndIf
EndFunction

; Lease the existing top-left tutorial component only while it is idle. The native
; notification and manual result popup work even if the field cannot be borrowed.
String overlayLast = ""
String savedCaption = ""
Bool oldHeads
Bool panelOwned
Bool panelChecked
Float panelWidth
Bool panelWritten
Bool panelVisible
Float oldTextX
Float oldAlpha
Bool oldField
Float oldFA
Float oldH

Function LoadDisplay()
    overlayPath = "root1.HUDNotificationsGroup_mc.TutorialText_mc"
    panelChecked = false
    overlayLast = ""
EndFunction

Bool Function HavePanel()
    If panelOwned
        Return true
    EndIf
    If panelChecked || !UI.IsMenuOpen("HUDMenu")
        Return false
    EndIf
    panelChecked = true
    String field = overlayPath + ".TutorialText_tf"
    panelWidth = UI.Get("HUDMenu",field+".width") as Float
    panelVisible = UI.Get("HUDMenu",overlayPath+".visible") as Bool
    If panelWidth < 65 || panelVisible
        Return false
    EndIf
    savedCaption = UI.Get("HUDMenu",field+".htmlText") as String
    oldHeads = UI.Get("HUDMenu",overlayPath+".TutorialHeads_mc.visible") as Bool
    If oldHeads
        UI.Set("HUDMenu",overlayPath+".TutorialHeads_mc.visible",false)
    EndIf
    oldAlpha = UI.Get("HUDMenu",overlayPath+".alpha") as Float
    oldField = UI.Get("HUDMenu",field+".visible") as Bool
    oldFA = UI.Get("HUDMenu",field+".alpha") as Float
    oldH = UI.Get("HUDMenu",field+".height") as Float
    oldTextX = UI.Get("HUDMenu",field+".x") as Float
    If oldTextX > 25
        UI.Set("HUDMenu",field+".x",14.0)
        UI.Set("HUDMenu",field+".width",panelWidth+oldTextX-14.0)
    EndIf
    UI.Set("HUDMenu",field+".visible",true)
    UI.Set("HUDMenu",field+".alpha",1.0)
    UI.Set("HUDMenu",field+".height",163.0)
    UI.Set("HUDMenu",overlayPath+".alpha",1.0)
    panelOwned = true
    Return true
EndFunction

Function HideDisplay()
    If panelOwned && overlayPath != "" && UI.IsMenuOpen("HUDMenu")
        String path = overlayPath + ".TutorialText_tf"
        String current = UI.Get("HUDMenu",path+".text") as String
        If overlayLast == "" || current == overlayLast
            UI.Set("HUDMenu",overlayPath+".visible",false)
            UI.Set("HUDMenu",path+".htmlText",savedCaption)
            UI.Set("HUDMenu",path+".height",oldH)
            UI.Set("HUDMenu",path+".width",panelWidth)
            UI.Set("HUDMenu",path+".x",oldTextX)
            UI.Set("HUDMenu",path+".alpha",oldFA)
            UI.Set("HUDMenu",path+".visible",oldField)
            UI.Set("HUDMenu",overlayPath+".alpha",oldAlpha)
        EndIf
        If oldHeads
            UI.Set("HUDMenu",overlayPath+".TutorialHeads_mc.visible",true)
        EndIf
    EndIf
    panelOwned = false
    overlayLast = ""
    savedCaption = ""
EndFunction

Function ConsiderLot(Int localID)
    Float x = ScrapRollLots.GuideX(localID)
    Float y = ScrapRollLots.GuideY(localID)
    Float sq = (x-rx)*(x-rx)+(y-ry)*(y-ry)
    If guideLot == 0 || sq < guideDistance
        guideLot = localID
        guideX = x
        guideY = y
        guideDistance = sq
    EndIf
EndFunction

; Read a bounded set of candidates. When few remain, a whole 16-bit word
; of already collected lots costs a single step. All destinations lie on
; measured building or land samples, including the last offshore island.
Function GuideTick()
    If !lotResults || boardProgress >= boardGoal || !activeFirst
        guideLot = 0
        Return
    EndIf
    If guideLot != 0 && !ClaimedLot(guideLot)
        guideDistance = (guideX-rx)*(guideX-rx)+(guideY-ry)*(guideY-ry)
    Else
        guideLot = 0
    EndIf
    Int budget = 7
    If guideLot == 0 || boardGoal-boardProgress <= 12
        budget = 78
    EndIf
    While budget > 0 && guideCursor < boardGoal
        Int[] words = activeFirst
        Int idx = guideCursor
        If idx >= 2048
            idx -= 2048
            words = activeLast
        EndIf
        Int bits = words[idx/16]
        If bits == 65535
            guideCursor += 16-(idx%16)
        Else
            If (bits/lotMasks[idx%16])%2 == 0
                ConsiderLot(lotBase+guideCursor)
                If budget > 12 && boardGoal-boardProgress > 12
                    budget = 12
                EndIf
            EndIf
            guideCursor += 1
        EndIf
        budget -= 1
    EndWhile
    If guideCursor >= boardGoal
        guideCursor = 0
    EndIf
EndFunction

String Function BoardNote()
    String prefix = "City  "
    If mapLevel == 2
        prefix = "Regions  "
    EndIf
    prefix += boardProgress + "/" + boardGoal
    If boardProgress >= boardGoal
        If mapLevel == 2 && courseRegion != 1
            Return prefix + "   F8  Commonwealth"
        EndIf
        Return prefix + "   Complete"
    ElseIf !guideLot
        Return prefix
    EndIf
    Float dx = guideX-rx
    Float dy = guideY-ry
    Float ahead = dx*stepX+dy*stepY
    Float side = dx*stepY-dy*stepX
    Float gap = Math.Sqrt(dx*dx+dy*dy)-radius*1.28
    String arrow = "Ahead"
    If gap < 0.0
        Return prefix + "   Roll forward"
    ElseIf ahead < -0.65*gap && Math.Abs(side) < 450.0
        arrow = "Turn back"
    ElseIf side > 400.0
        arrow = "Right"
    ElseIf side < -400.0
        arrow = "Left"
    EndIf
    Float rangeM = gap*diameter/(2.0*radius)
    If rangeM >= 1000.0
        Return prefix + "    " + arrow + "  " + ScrapRollHud.LengthM(rangeM)
    EndIf
    Return prefix + "    " + arrow + "  " + ((rangeM+0.5) as Int) + " m"
EndFunction

String Function RouteNote()
    If boardGoal > 0 && (mapLevel == 1 || mapLevel == 2)
        Return BoardNote()
    EndIf
    If mapLevel > 0 && (grade < gates.Length-1 || mapLevel != 3 || won)
        If (px > 9530.0 && stepX > 0.32) || (px < -9530.0 && stepX < -0.32) || (py > 9530.0 && stepY > 0.32) || (py < -9530.0 && stepY < -0.32)
            Return "    Turn back"
        EndIf
    EndIf
    If mapLevel == 3
        If grade == gates.Length-1 && !won
            Float dx = -4372.0-rx
            Float dy = 5543.0-ry
            Float ahead = dx*stepX+dy*stepY
            Float side = dx*stepY-dy*stepX
            If ahead < -100.0
                Return "    Turn back"
            ElseIf side > 525.0
                Return "    Turn right"
            ElseIf side < -525.0
                Return "    Turn left"
            EndIf
            Return "    Straight ahead"
        EndIf
        Return "    Earth"
    ElseIf mapLevel == 2
        Return "    Greater Boston"
    ElseIf mapLevel == 1
        Return "    Boston Streets"
    ElseIf diameter >= 24.0
        Return "    F8  Resume map"
    ElseIf diameter >= 9.0
        Return "    Towns only"
    EndIf
    Return ""
EndFunction

Bool Function Frame(Int screen)
    If screen != 5 && screen != 6
        Return false
    EndIf
    ; Snapshot one complete score before any slow UI or formatting calls.
    ; Later pickups can queue the next frame without starving this one.
    Int drawCount = updates
    Float drawSize = diameter
    Int drawGrade = grade
    Float drawProgress = progress
    String drawName = pickup
    String drawHint = info
    Int drawTime = clock
    String drawRoute = RouteNote()
    If screen == 6 && (drawCount != collected || drawCount != updates)
        Return false
    EndIf
    If !HavePanel()
        Return false
    EndIf
    String field = overlayPath + ".TutorialText_tf.text"
    If overlayLast != ""
        String current = UI.Get("HUDMenu",field) as String
        If current != overlayLast
            HideDisplay()
            Return false
        EndIf
    EndIf
    String title = "FREE PLAY"
    If timed
        title = "TIME ATTACK"
    ElseIf live
        title = "SCAVENGE"
    EndIf
    String view = title + "      " + ScrapRollHud.Clock(drawTime)
    If drawSize > 12.0
        Float factor = drawSize/CourseDiameter(drawSize)
        If factor < 10.0
            Int q = (factor*100.0+0.5) as Int
            view += "    MAP 1:" + (q/100) + "." + ScrapRollHud.Pair(q%100)
        Else
            view += "    MAP 1:" + ((factor+0.5) as Int)
        EndIf
    EndIf
    view += "\n" + ScrapRollHud.LengthM(drawSize) + "      " + ScrapRollHud.Items(drawCount)
    If boardGoal > 0 && (mapLevel == 1 || mapLevel == 2)
        view += "\n" + drawRoute
    ElseIf drawGrade == gates.Length-1 && !won
        view += "\n" + ranks[drawGrade] + "    Ready" + drawRoute
    Else
        view += "\n" + ranks[drawGrade] + "    " + ((drawProgress*100) as Int) + "%" + drawRoute
    EndIf
    If screen == 5
        view = title + "    " + ScrapRollHud.LengthM(drawSize) + "\n" + site + "\n"
        If drawTime > 0
            view += "Ready    " + drawTime
        Else
            view += "Go!"
        EndIf
    ElseIf drawHint != ""
        view += "\n" + drawHint
    ElseIf drawName != ""
        view += "\n+ " + drawName
    EndIf
    If screen == 6 && phase != 6
        Return false
    EndIf
    If view == overlayLast && overlayLast != ""
        Return true
    EndIf
    panelWritten = UI.Set("HUDMenu",field,view)
    If !panelWritten
        HideDisplay()
        Return false
    EndIf
    If overlayLast == ""
        UI.Set("HUDMenu",overlayPath+".visible",true)
    EndIf
    overlayLast = UI.Get("HUDMenu",field) as String
    Return true
EndFunction

Function Hint(String line)
    ; A native clock read may yield to Scoreboard. Publish the deadline
    ; before the new text so the previous expiry cannot clear a fresh hint.
    infoTo = Utility.GetCurrentRealTime()+2.35
    info = line
EndFunction

Function Scoreboard(Int id)
    workHUD = true
    Int seconds = -1
    While id == generation && phase == 6
        Float now = Utility.GetCurrentRealTime()
        If info != "" && now >= infoTo
            info = ""
        EndIf
        Int settled = updates
        Int second = clock
        String hintText = info
        Bool updateGuide = false
        If boardGoal > 0
            guidePass = (guidePass+1)%3
            If guidePass == 1 || noteCount != settled
                GuideTick()
                updateGuide = true
            EndIf
        EndIf
        If settled == collected && (seconds != second || noteCount != settled || lastInfo != hintText || updateGuide)
            If Frame(6)
                noteCount = settled
                lastInfo = hintText
                seconds = second
            ElseIf now >= noteNext && settled == collected && phase == 6 && generation == id
                String name = ""
                If noteCount != settled
                    name = pickup
                EndIf
                If hintText != "" && hintText != lastInfo
                    ScrapRollHud.Notify(timed,second,diameter,settled,"",hintText)
                    lastInfo = hintText
                    noteNext = now+1.75
                ElseIf noteCount != settled || (timed && second % 5 == 0 && second != seconds) || (timed && second <= 10 && second != seconds)
                    ScrapRollHud.Notify(timed,second,diameter,settled,name,"")
                    noteCount = settled
                    seconds = second
                    noteNext = now+1.7
                EndIf
            EndIf
        EndIf
        Utility.Wait(0.12)
    EndWhile
    workHUD = false
EndFunction

; A streaming fade can appear after the arrival check during a street turn.
; Never dismiss a loading screen, a scene, a choice, or one of our transitions.
Bool Function CoveredStreet(Int id, Float now)
    If yard
        Return false
    EndIf
    Bool dark = UI.IsMenuOpen("FaderMenu")
    If id != generation || phase != 6 || abort || closing
        Return true
    EndIf
    If !dark
        If screenSince >= 0.0
            screenSince = -1.0
            revealRequested = false
            ReleasePedals()
            Return true
        EndIf
        Return false
    EndIf
    If screenSince < 0.0
        screenSince = now
        ReleasePedals()
        Return true
    EndIf
    If revealRequested || now-screenSince < 3.0 || busy || coverOpen || confirmExit || finishQueued
        Return true
    EndIf
    If !UI.IsMenuOpen("HUDMenu") || UI.IsMenuOpen("LoadingMenu") || Utility.IsInMenuMode()
        Return true
    EndIf
    If !pilot || !pilot.Is3DLoaded() || pilot.IsInScene()
        Return true
    EndIf
    Cell here = pilot.GetParentCell()
    If here && here == activeCell && here.IsAttached() && UI.IsMenuOpen("FaderMenu") && !UI.IsMenuOpen("LoadingMenu")
        If id == generation && phase == 6 && !busy && !abort && !closing && !coverOpen && !confirmExit
            revealRequested = true
            viewRestores += 1
            Game.FadeOutGame(false,true,0.0,1.0,false)
        EndIf
    EndIf
    Return true
EndFunction

Function UpdateClock(Int id)
    While id == generation && phase == 6
        Float now = Utility.GetCurrentRealTime()
        If id != generation || phase != 6
            Return
        EndIf
        Bool occluded = CoveredStreet(id,now)
        If id != generation || phase != 6
            Return
        EndIf
        Float spanTime = now - stamp
        If spanTime > 0 && !confirmExit && !occluded
            elapsed += spanTime
        EndIf
        stamp = now
        If timed
            clock = 180 - (elapsed as Int)
            If elapsed >= 180.0
                elapsed = 180
                clock = 0
                finishQueued = true
            EndIf
        Else
            clock = elapsed as Int
        EndIf
        If finishQueued && phase == 6 && generation == id && !confirmExit
            Finish()
            ; A rejected door request can briefly own busy at the time limit.
            ; Keep ticking until the end screen or a new generation takes over.
            If phase != 6 || generation != id
                Return
            EndIf
        EndIf
        Utility.Wait(0.08)
    EndWhile
EndFunction

; Only the playing and replay screens accept F6. Cancel must not restart
; any worker or charge the player for time spent in the confirmation dialog.
Function AskToLeave()
    If busy || closing || abort || (phase != 6 && phase != 7) || Utility.IsInMenuMode()
        Return
    EndIf
    If busy || closing || abort || (phase != 6 && phase != 7)
        Return
    EndIf
    busy = true
    confirmExit = true
    ReleasePedals()
    emergency = false
    Int prior = phase
    Int token = generation
    Int ticket = WatchChoice()
    Int answer = -1
    If prior == 6
        answer = Ask(0x836)
    Else
        answer = Ask(0x837)
    EndIf
    If !AnswerChoice(ticket)
        Return
    EndIf
    ; Let Enter release before resuming. A late reply cannot touch another run.
    Utility.Wait(0.24)
    If phase != prior || token != generation || closing || abort
        confirmExit = false
        Return
    EndIf
    If answer != 1
        stamp = Utility.GetCurrentRealTime()
        confirmExit = false
        busy = false
        Return
    EndIf
    returningToMenu = true
    confirmExit = false
    If prior == 6
        CloseScore()
        ShowScore(true)
    EndIf
    LeaveForMenu()
EndFunction

Function LeaveForMenu()
    returningToMenu = true
    StopAll()
    ; A dedicated session has no home cell to stream on its way out.
    Game.QuitToMainMenu()
EndFunction

Function Finish()
    If phase != 6 || busy
        Return
    EndIf
    busy = true
    CloseScore()
    ShowScore(false)
    Debug.Notification("Enter   Play again       F6   Main menu")
    busy = false
EndFunction

Function CloseScore()
    phase = 9
    PauseWorkers()
    SettleScore()
    ; Only a full three minutes qualifies for the best at this starting size.
    If timed && clock == 0
        Int cm = (diameter*100.0 + 0.50001) as Int
        If cm > records[initial]
            records[initial] = cm
        EndIf
        personal = records[initial]
    EndIf
    If won
        info = "Boston collected!"
    Else
        info = ""
    EndIf
    phase = 7
    HideDisplay()
EndFunction

Function ShowScore(Bool toMenu)
    String title = ranks[grade]
    If won
        title = "Boston collected!"
    EndIf
    Int best = personal
    If timed && clock > 0
        best = 0
    EndIf
    String location = site
    If lastWasLot && pickup != ""
        location += "\nLast pickup    " + pickup
    EndIf
    ScrapRollHud.ShowResult(timed,clock,diameter,collected,title,location,best,180,live,initialM,toMenu)
    ; Wait excludes paused menu time. The result stays up for a manual photo.
    Utility.Wait(0.32)
EndFunction

; The two timelines have the same frame contract. They never take input.
; A native fade remains available if extended menus are unavailable.
String coverName = ""
Int coverCount
Int coverFallback
Int coverBefore
Int coverAfter
Bool coverOpen
Bool coverFaded

Bool Function OpenShutter()
    String k = coverName
    If k == "" || abort || closing
        Return false
    EndIf
    If !UI.IsMenuRegistered(k)
        UI:MenuData config = new UI:MenuData
        config.menuFlags = 0x00300302
        config.movieFlags = 3
        config.extendedFlags = 0
        config.depth = 16
        If !UI.RegisterCustomMenu(k,k,"root1",config)
            Return false
        EndIf
    EndIf
    If !UI.OpenMenu(k)
        Return false
    EndIf
    Int n = 0
    While n < 24 && coverName == k && !abort && !closing && !UI.IsMenuOpen(k)
        Utility.WaitMenuMode(0.04)
        n += 1
    EndWhile
    If coverName != k || abort || closing || !UI.IsMenuOpen(k)
        Return false
    EndIf
    coverOpen = true
    ; AlwaysOpen retains the previous movie object after CloseMenu.
    ; Each trip must start with a closing wipe, including consecutive DLC hops.
    Var[] rewind = new Var[1]
    rewind[0] = 1
    UI.Invoke(k,"root1.gotoAndPlay",rewind)
    Utility.WaitMenuMode(0.84)
    n = 0
    coverBefore = UI.Get(k,"root1.currentFrame") as Int
    While coverBefore > 0 && coverBefore < 48 && n < 20 && !abort && !closing
        Utility.WaitMenuMode(0.055)
        coverBefore = UI.Get(k,"root1.currentFrame") as Int
        n += 1
    EndWhile
    Return coverBefore >= 48 && coverBefore < 7201 && !abort && !closing
EndFunction

Function BeginCover(Bool regional)
    coverBefore = 0
    coverAfter = 0
    coverCount += 1
    If regional
        coverName = "ScrapRollTransit"
    Else
        coverName = "ScrapRollIris"
    EndIf
    If !OpenShutter() && !abort && !closing
        coverFallback += 1
        coverFaded = true
        Game.FadeOutGame(true,true,0.0,0.40,false)
        Utility.WaitMenuMode(0.46)
    EndIf
EndFunction

Function EndCover(Bool reveal)
    String k = coverName
    If k == "" && !coverFaded
        Return
    EndIf
    If coverFaded
        Game.FadeOutGame(false,true,0.0,0.42,false)
        coverFaded = false
    EndIf
    If k != "" && UI.IsMenuRegistered(k)
        If reveal && !abort && !closing && coverOpen
            If !UI.IsMenuOpen(k)
                UI.OpenMenu(k)
                Utility.WaitMenuMode(0.1)
            EndIf
            If UI.IsMenuOpen(k)
                Var[] args = new Var[1]
                args[0] = 7201
                UI.Invoke(k,"root1.gotoAndPlay",args)
                Utility.WaitMenuMode(0.81)
                coverAfter = UI.Get(k,"root1.currentFrame") as Int
                Int n = 0
                While coverAfter >= 7201 && coverAfter < 7248 && n < 20 && !abort && !closing
                    Utility.WaitMenuMode(0.055)
                    coverAfter = UI.Get(k,"root1.currentFrame") as Int
                    n += 1
                EndWhile
            EndIf
        EndIf
        UI.CloseMenu(k)
    EndIf
    coverName = ""
    coverOpen = false
EndFunction

Function Transit(Bool escape, Bool manual = false)
    If phase != 6 || busy
        Return
    EndIf
    If mapLevel > 0
        If escape
            busy = true
            TravelRegion(4)
        Else
            Hint("F8   Region travel")
        EndIf
        Return
    EndIf
    busy = true
    Int before = generation
    Int selected = 0
    If !escape
        selected = ScrapRollRoutes.Contact(diameter,false)
        String link = ScrapRollRoutes.NameForRoute(selected)
        If link == ""
            If diameter >= 650.0
                Hint("Entrances closed. Hold F7.")
            ElseIf diameter >= 9.0
                Hint("Towns only. Hold F7 to escape.")
            Else
                Int denied = ScrapRollRoutes.Contact(diameter,true)
                If (denied > 0 && denied < 100) || denied == 112
                    Hint("Too big. " + ScrapRollRoutes.NameForRoute(denied))
                Else
                    Hint("No door nearby. Hold F7 to escape.")
                EndIf
            EndIf
            busy = false
            Return
        EndIf
        Hint(link)
    EndIf
    If abort || closing || phase != 6 || generation != before
        Return
    EndIf
    phase = 4
    PauseWorkers()
    HideDisplay()
    LoadDisplay()
    ClearField(false)
    If abort
        StopAll()
        Return
    EndIf
    Bool ok = false
    If escape
        If manual
            ok = ScrapRollRoutes.Emergency(diameter)
        Else
            ok = ScrapRollRoutes.Escape()
        EndIf
    Else
        ok = ScrapRollRoutes.FollowContact(selected,diameter)
    EndIf
    If !abort && ReadyField(ok)
        If ok
            If escape
                If yard
                    Hint("Open yard. Size and score preserved.")
                Else
                    Hint("Escaped. Hold F7 here for the yard.")
                EndIf
            Else
                Hint("Route cleared")
            EndIf
        Else
            Hint("Route unavailable. Hold F7 to escape.")
        EndIf
        StartRolling()
    Else
        StopAll()
    EndIf
EndFunction

Function Supervise(Int id)
    Int refresh = 0
    While phase == 6 && id == generation
        If pilot.IsDead()
            StopAll()
            Return
        EndIf
        If id == generation && phase == 6 && !KeepHidden()
            If id == generation && phase == 6 && !closing
                Debug.Notification("Round stopped. Stealth protection lost.")
                StopAll()
            EndIf
            Return
        EndIf
        If phase == 6 && id == generation
            If !busy && !confirmExit && !finishQueued && !refreshing && CourseMap(diameter,courseRegion) > visitedMap && (!nativeLots || (processingItem < 0 && nextIn == nextOut))
                If !busy && id == generation && phase == 6 && !abort && !closing
                    busy = true
                    TravelRegion(0)
                    Return
                EndIf
            EndIf
            If yard && pz < -135 && !busy
                Transit(true)
                If phase != 6 || id != generation
                    Return
                EndIf
            EndIf
            Cell here = pilot.GetParentCell()
            If here && here != activeCell
                If here.IsInterior() || indoor || activeWorld != pilot.GetWorldSpace()
                    If !busy && id == generation && phase == 6
                        busy = true
                        phase = 4
                        PauseWorkers()
                        ClearField(false)
                        If !abort && ReadyField(false)
                            StartRolling()
                        Else
                            StopAll()
                        EndIf
                        Return
                    EndIf
                    ; A concurrent door request can be rejected without starting a new
                    ; worker. Keep watching until a transfer actually starts.
                Else
                    activeCell = here
                    refresh = 0
                EndIf
            EndIf
            If !yard && !busy && refresh <= 0 && id == generation && phase == 6
                If !CheckEvents(false) && id == generation && phase == 6 && !closing
                    Debug.Notification("Round stopped. Stadium triggers are still active.")
                    StopAll()
                    Return
                EndIf
                refresh = 8
            EndIf
            refresh -= 1
            If generation == id && phase == 6
                Tune(false)
            EndIf
        EndIf
        Utility.Wait(0.38)
    EndWhile
EndFunction


; Optional load-order-specific catalog. Never walk 29,000 keys in the live game.
; The atlas contains FLST indexes and reference effects made by tools/atlas.py.
Bool libraryReady
Int expanded
Int worldFound
Int customLoaded
Int extensionFailures
Int nextRow
Int processingItem = -1
FormList suppliedJunk
FormList suppliedGear
FormList suppliedScene
FormList suppliedArt
FormList forbidden
FormList visualIndex
FormList shapeIndex
FormList labelIndex
FormList[] shelves
Int[] stockCount
Int totalJunk
Int totalGear
Int totalScene
Int totalDisplay
Form[] sourceLabel
VisualEffect[] projectionTable
Int[] rowNumber
Int[] shelfTier
Int[] axisNumber
Int[] category
Float[] outside
Float[] bottom
Float[] tipHeight
Float[] prominence
Float[] localScale
Int[] reserved
String[] classNames

FormList Function SourceTable(Int id)
    Return LocalForm(0x7C0000 + id) as FormList
EndFunction

FormList Function VisualTable(Int id)
    Return LocalForm(0x1000 + id) as FormList
EndFunction

Function PrepareLibrary()
    libraryReady = false
    expanded = 0
    customLoaded = 0
    worldFound = 0
    extensionFailures = 0
    processingItem = -1
    If !Game.IsPluginInstalled("ScrapRoll.esp")
        Return
    EndIf
    suppliedJunk = SourceTable(0x800)
    forbidden = SourceTable(0x801)
    suppliedGear = SourceTable(0x802)
    suppliedScene = SourceTable(0x803)
    suppliedArt = SourceTable(0x804)
    actorCatalog = SourceTable(0x805)
    actorTemplates = SourceTable(0x806)
    actorWorlds = SourceTable(0x807)
    actorCells = SourceTable(0x808)
    visualIndex = VisualTable(0x810)
    shapeIndex = VisualTable(0x811)
    labelIndex = VisualTable(0x812)
    If !suppliedJunk || !suppliedGear || !suppliedScene || !forbidden || !visualIndex || !shapeIndex || !labelIndex
        Return
    EndIf
    totalJunk = suppliedJunk.GetSize()
    totalGear = suppliedGear.GetSize()
    totalScene = suppliedScene.GetSize()
    totalDisplay = 0
    If suppliedArt
        totalDisplay = suppliedArt.GetSize()
    EndIf
    expanded = totalJunk + totalGear + totalScene + totalDisplay
    If expanded <= 0 || visualIndex.GetSize()!=expanded || shapeIndex.GetSize()!=expanded || labelIndex.GetSize()!=expanded
        Debug.Notification("Catalog mismatch. Using the base course.")
        Return
    EndIf
    shelves = new FormList[17]
    stockCount = new Int[17]
    Int k = 0
    While k < 17
        shelves[k] = VisualTable(0x820+k)
        If shelves[k]
            stockCount[k] = shelves[k].GetSize()
        EndIf
        k += 1
    EndWhile
    sourceLabel = new Form[96]
    projectionTable = new VisualEffect[96]
    rowNumber = new Int[96]
    shelfTier = new Int[96]
    axisNumber = new Int[96]
    category = new Int[96]
    outside = new Float[96]
    bottom = new Float[96]
    tipHeight = new Float[96]
    prominence = new Float[96]
    localScale = new Float[96]
    reserved = new Int[96]
    nextRow = 0
    classNames = new String[17]
    classNames[0] = "Gear"
    classNames[1] = "Supply"
    classNames[2] = "Tree"
    classNames[3] = "Street lamp"
    classNames[4] = "Vehicle"
    classNames[5] = "Rubble"
    classNames[6] = "Furniture"
    classNames[7] = "Barrel"
    classNames[8] = "Container"
    classNames[9] = "House"
    classNames[10] = "Structure"
    classNames[11] = "Scenery"
    classNames[12] = "Desk lamp"
    classNames[13] = "Light fixture"
    classNames[14] = "Oil lamp"
    classNames[15] = "Cardboard box"
    classNames[16] = "Cart"
    libraryReady = true
EndFunction

; One bounded working set, shared by field refs, the pending queue and retained pieces.
; Reusing a row cannot change the identity or appearance of a surviving attachment.
Int Function AvailableRow()
    Int remaining = 96
    While remaining > 0
        Int slot = nextRow
        nextRow = (nextRow+1)%96
        Int id = slot + 256
        If reserved[slot] == 0 && id != processingItem && id != looseItem && kept.Find(id,0) < 0 && objects.Find(id,0) < 0 && inbox.Find(id,0) < 0
            reserved[slot] = 1
            Return slot
        EndIf
        remaining -= 1
    EndWhile
    Return -1
EndFunction

Form Function CatalogName(Int row)
    If row < totalJunk
        Return suppliedJunk.GetAt(row)
    EndIf
    row -= totalJunk
    If row < totalGear
        Return suppliedGear.GetAt(row)
    EndIf
    row -= totalGear
    If row < totalScene
        Return suppliedScene.GetAt(row)
    EndIf
    row -= totalScene
    If suppliedArt && row >= 0 && row < totalDisplay
        Return suppliedArt.GetAt(row)
    EndIf
    Return None
EndFunction

Int Function GetRow(VisualEffect art, Int expected, Float factor)
    If !art || !libraryReady || factor <= 0.0
        Return -1
    EndIf
    Int code = Math.LogicalAnd(art.GetFormID(),0x00FFFFFF)
    Int row = code%65536
    Int shape = code/65536 - 1
    If shape < 0 || shape >= 119 || row >= expanded || (expected >= 0 && expected != row)
        extensionFailures += 1
        Return -1
    EndIf
    Int findRow = rowNumber.Find(row+1,0)
    If findRow >= 0 && localScale[findRow] == factor && projectionTable[findRow] == art
        Return findRow+256
    EndIf
    Form geometry = shapeIndex.GetAt(row)
    Form kind = labelIndex.GetAt(row)
    Form nameSource = CatalogName(row)
    If !geometry || !kind || !nameSource
        extensionFailures += 1
        Return -1
    EndIf
    Int packed = Math.LogicalAnd(geometry.GetFormID(),0xFFFFFF)
    Int subtype = Math.LogicalAnd(kind.GetFormID(),0xFFFFFF) - 0x1880
    If packed < 0x800000 || subtype < 0 || subtype >= classNames.Length
        extensionFailures += 1
        Return -1
    EndIf
    packed -= 0x800000
    Int t = shape/7
    Int profile = shape % 7
    Float d = (packed/32768) * (gates[t]*69.99125*2.50/255.0) * factor
    Int slot = AvailableRow()
    If slot < 0
        Return -1
    EndIf
    sourceLabel[slot] = nameSource
    shelfTier[slot] = t
    category[slot] = subtype
    axisNumber[slot] = profile
    localScale[slot] = factor
    outside[slot] = d
    tipHeight[slot] = d*((packed/256)%128)/96.0
    bottom[slot] = d*((packed%256)-128)/112.0
    prominence[slot] = 0.0
    If profile == 1
        prominence[slot] = 0.58
    ElseIf profile > 1
        prominence[slot] = 1.0
    EndIf
    If subtype == 2 || subtype == 3
        prominence[slot] = 1.0
    EndIf
    projectionTable[slot] = art
    rowNumber[slot] = row+1
    reserved[slot] = 0
    customLoaded += 1
    Return slot+256
EndFunction

Int Function FromShelf(Int t)
    If t < 0 || t >= 17 || !libraryReady || stockCount[t] < 1
        Return -1
    EndIf
    Int entry = Utility.RandomInt(0,stockCount[t]-1)
    VisualEffect art = shelves[t].GetAt(entry) as VisualEffect
    Return GetRow(art,-1,1.0)
EndFunction

Int Function FromInventory(Form formType, Float actualScale)
    If !libraryReady || !formType
        Return -1
    EndIf
    Int k = suppliedJunk.Find(formType)
    If k < 0
        k = suppliedGear.Find(formType)
        If k < 0
            Return -1
        EndIf
        k += totalJunk
    EndIf
    VisualEffect fxItem = visualIndex.GetAt(k) as VisualEffect
    Int i = GetRow(fxItem,k,actualScale)
    If i < 256 || sourceLabel[i-256] != formType
        Return -1
    EndIf
    Return i
EndFunction

; The native measurements are unscaled OBND dimensions. Long objects need less
; clearance than a similarly long crate. This is also the formula in tools/atlas.py.
Float Function SizeRequired(ObjectReference r, Float factor)
    Float x = r.GetWidth()
    Float y = r.GetLength()
    Float z = r.GetHeight()
    If factor <= 0 || x < 0 || y < 0 || z < 0 || x+y+z < 2.0
        Return 99999.0
    EndIf
    Float tmp
    If x > y
        tmp = y
        y = x
        x = tmp
    EndIf
    If y > z
        tmp = z
        z = y
        y = tmp
    EndIf
    If x > y
        tmp = y
        y = x
        x = tmp
    EndIf
    Return (0.15*x+0.35*y+0.50*z)*factor/52.4934375
EndFunction


; Borrow only reviewed individual placements in the Commonwealth. Never apply a
; base-type hide to unreviewed or precombined objects. Return on every transfer.
ObjectReference[] borrowed
Bool[] claimedSolid
Int restoredCount
Int borrowedCount
Int groveTaken
Int resourcesTaken

Function GiveBack(Int slot, Bool counted)
    ObjectReference target = borrowed[slot]
    If target && !target.IsDeleted() && target.IsDisabled()
        Int attempt = 0
        While attempt < 3 && target.IsDisabled()
            If attempt > 0
                Utility.Wait(0.08)
            EndIf
            target.Enable(false)
            attempt += 1
        EndWhile
        If target.IsDisabled()
            ; Keep the reference for the next transfer and final cleanup.
            Return
        EndIf
        If counted
            restoredCount += 1
        EndIf
    EndIf
    borrowed[slot] = None
EndFunction

Function RestoreLandscape()
    If !borrowed
        Return
    EndIf
    Int n = 0
    While n < borrowed.Length
        If borrowed[n]
            GiveBack(n,claimedSolid && claimedSolid[n])
        EndIf
        n += 1
    EndWhile
EndFunction

Function MarkSolid(Int slot, Int refId, Int baseId, Float tx, Float ty, Float ground, Float refX, Float refY, Float refZ, Float trunkR, Int id, Float oldX, Float oldY)
    If finishQueued || borrowed[slot] || claimedSolid[slot] || generation != id || phase != 6 || (nextIn+1)%inbox.Length == nextOut
        Return
    EndIf
    ; Project onto this sweep, never across a location change.
    Float ax = rx-tx
    Float ay = ry-ty
    Float dx = rx-oldX
    Float dy = ry-oldY
    Float sq = dx*dx+dy*dy
    If sq > 0.01 && sq < 640000.0
        Float k = (ax*dx+ay*dy)/sq
        If k > 1.0
            k = 1.0
        EndIf
        If k > 0.0
            ax -= dx*k
            ay -= dy*k
        EndIf
    EndIf
    Float reachSolid = radius+trunkR
    If ax*ax+ay*ay > reachSolid*reachSolid || pz > ground+100.0+radius*0.33 || pz < ground-65.0
        Return
    EndIf
    Int item = -1
    Float expected = 1.0
    If slot < 2
        item = highlights[13]
        If slot == 0
            expected = 1.06
        Else
            expected = 0.94
        EndIf
    Else
        If slot == 6
            expected = 0.97
        EndIf
        item = tagsB.Find(baseId,0)
        If item >= 0
            item += 128
        Else
            item = tags.Find(baseId,0)
        EndIf
    EndIf
    If item < 0 || TierOf(item) > grade || pilot.GetWorldSpace() != activeWorld
        Return
    EndIf
    ObjectReference target = Game.GetForm(refId) as ObjectReference
    If !target || target.IsDeleted() || target.IsDisabled() || !target.Is3DLoaded() || target.GetBaseObject() != Game.GetForm(baseId)
        Return
    EndIf
    If target.IsQuestItem() || target.IsActivationBlocked() || target.GetActorOwner() || target.GetFactionOwner() || target.GetActorRefOwner()
        Return
    EndIf
    If Math.Abs(target.GetScale()-expected)>0.025 || Math.Abs(target.GetPositionX()-refX)>3 || Math.Abs(target.GetPositionY()-refY)>3 || Math.Abs(target.GetPositionZ()-refZ)>3
        Return
    EndIf
    If generation != id || phase != 6 || (nextIn+1)%inbox.Length == nextOut || target.IsDisabled()
        Return
    EndIf
    borrowed[slot] = target
    target.Disable(false)
    If target.IsDisabled() && AcceptingContacts() && generation == id && phase == 6
        claimedSolid[slot] = true
        inbox[nextIn] = item
        nextIn = (nextIn+1)%inbox.Length
        acceptedHits += 1
        borrowedCount += 1
        If slot < 2
            groveTaken += 1
        Else
            resourcesTaken += 1
        EndIf
    Else
        GiveBack(slot,false)
    EndIf
EndFunction

Function Landscape(Int id, Float oldX, Float oldY)
    If yard || indoor || grade < 8 || !borrowed || !claimedSolid || !activeWorld || generation != id || phase != 6
        Return
    EndIf
    ; Broad regions avoid resolving any references on ordinary movement.
    If grade >= 13 && rx < -67200.0 && ry > 76000.0
        If activeWorld == Game.GetForm(0x3c)
            If rx < -75000.0
                MarkSolid(0,0x2368F,0x4A071,-77344.0,89089.0,7790.0,-77326.55,89093.16,7709.66,16.0,id,oldX,oldY)
            Else
                MarkSolid(1,0x2C6A9,0x4A076,-69136.0,77846.0,7225.0,-69139.21,77845.98,7195.99,22.0,id,oldX,oldY)
            EndIf
        EndIf
    ElseIf rx > -40800 && rx < -36800 && ry > 55300 && ry < 60500
        If activeWorld == Game.GetForm(0x3c)
            MarkSolid(2,0x1B2BC,0x183D03,-39054.18,56664.10,3887.39,-39054.18,56664.10,3887.28,13.0,id,oldX,oldY)
            MarkSolid(3,0x1B2B8,0x183D03,-38961.57,58736.04,3888.0,-38961.57,58736.04,3887.28,13.0,id,oldX,oldY)
            MarkSolid(4,0x1B2B9,0x183D03,-39430.22,59198.40,3871.22,-39430.22,59198.40,3867.31,13.0,id,oldX,oldY)
            MarkSolid(5,0x1B2BA,0x183D03,-38046.40,57772.71,3891.97,-38046.40,57772.71,3887.28,13.0,id,oldX,oldY)
        EndIf
    ElseIf rx > 53900 && rx < 56500 && ry > 47500 && ry < 50200
        If activeWorld == Game.GetForm(0x3c)
            MarkSolid(6,0x193E99,0x18CD4,55210.22,48860.06,805.01,55210.22,48860.06,788.37,22.0,id,oldX,oldY)
        EndIf
    ElseIf rx > 27800 && rx < 30400 && ry > 65300 && ry < 67900
        If activeWorld == Game.GetForm(0x3c)
            MarkSolid(7,0x15A033,0x18CD4,29103.30,66576.21,2174.99,29103.30,66576.21,2153.68,22.0,id,oldX,oldY)
        EndIf
    EndIf
EndFunction
