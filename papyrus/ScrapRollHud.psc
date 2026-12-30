Scriptname ScrapRollHud Hidden
; English interface text. The exact collected-item name is supplied by the live game.

string Function Pair(int number) Global
    if number < 10
        return "0" + number
    endif
    return number as string
EndFunction

; A hundredth of a kilometre is ten metres. The halfway point is always
; a whole metre, so discarding fractions here cannot change which way to round.
string Function Kilometres(int wholeMetres) Global
    int hundredths = (wholeMetres + 5) / 10
    return ((hundredths / 100) as string) + "." + Pair(hundredths % 100) + " km"
EndFunction

string Function LengthCM(int cm) Global
    if cm < 0
        cm = 0
    elseif cm >= 100000
        return Kilometres(cm / 100)
    endif
    return ((cm / 100) as string) + "." + Pair(cm % 100) + " m"
EndFunction

string Function LengthM(float metres) Global
    if metres <= 0.0
        return LengthCM(0)
    elseif metres >= 1000.0
        ; Convert whole metres directly. A city-scale diameter can exceed
        ; the range of a signed Papyrus integer when measured in centimetres.
        return Kilometres(metres as int)
    endif
    return LengthCM((metres * 100.0 + 0.50001) as int)
EndFunction

string Function Clock(int seconds) Global
    if seconds < 0
        seconds = 0
    endif
    return Pair(seconds / 60) + ":" + Pair(seconds % 60)
EndFunction

string Function Items(int count) Global
    if count == 1
        return "1 item"
    endif
    return (count as string) + " items"
EndFunction

; Native Fallout 4 fallback. Let the quest coalesce rapid pickups and pace
; notifications. Pass an empty pickup if nothing was collected this tick.
Function Notify(bool timed, int seconds, float metres, int count, string pickup = "", string info = "") Global
    string value = LengthM(metres) + "    " + Clock(seconds)
    if info != ""
        value += "    " + info
    elseif pickup != ""
        value += "    + " + pickup
    elseif timed
        value += " left    " + Items(count)
    else
        value += "    " + Items(count)
    endif
    Debug.Notification(value)
EndFunction

; Call once after stopping the round. The normal modal stays up for a
; manual screenshot until dismissed. It never takes or uploads a picture.
Function ShowResult(bool timed, int seconds, float metres, int count, string gradeName, string location, int bestCM = 0, int limit = 180, bool live = false, float startMetres = 0.18, bool toMenu = false) Global
    string mode = "FREE PLAY"
    if timed
        mode = "TIME ATTACK"
        if toMenu && seconds > 0
            seconds = limit - seconds
            mode = "TIME ATTACK\nEARLY FINISH"
        else
            seconds = limit
        endif
    elseif live
        mode = "SCAVENGE"
    endif
    string summary = "SCRAP ROLL    /    " + mode + "    " + Clock(seconds)
    summary += "\n" + location
    summary += "\n\n" + LengthM(metres) + "    /    " + Items(count)
    if gradeName != ""
        summary += "    /    " + gradeName
    endif
    summary += "\nStart  " + LengthM(startMetres)
    if bestCM > 0
        summary += "    /    Best  " + LengthCM(bestCM)
    endif
    if toMenu
        summary += "\n\nConfirm to return to the main menu."
    endif
    Debug.MessageBox(summary)
EndFunction
