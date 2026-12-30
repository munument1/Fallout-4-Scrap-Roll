Scriptname ScrapRollMotion Hidden
; The step below reads world-space player motion only. It moves no refs, calls no
; physics solver and does not depend on camera yaw for the direction of rolling.

Float Function Wrap(Float degrees) Global
    While degrees > 180.0
        degrees -= 360.0
    EndWhile
    While degrees < -180.0
        degrees += 360.0
    EndWhile
    Return degrees
EndFunction

Float Function Aim(Float y, Float x) Global
    If x > 0.000001
        Return Math.Atan(y/x)
    ElseIf x < -0.000001
        If y >= 0
            Return Math.Atan(y/x)+180
        EndIf
        Return Math.Atan(y/x)-180
    ElseIf y > 0
        Return 90
    ElseIf y < 0
        Return -90
    EndIf
    Return 0
EndFunction

; q is the quaternion (w,x,y,z) stored in indices 18..21 of the shared vector.
; Keep an Euler representation only for the game engine's translation call.
Function WriteAngles(Float[] a) Global
    Float w = a[18]
    Float x = a[19]
    Float y = a[20]
    Float z = a[21]
    ; Runtime socket calibration gives Rx(-x) Ry(-y) Rz(-z), in this order.
    Float h = -2.0*(x*z+w*y)
    Float u
    Float v
    Float t
    If h >= 0.999995 || h <= -0.999995
        t = a[17]
        If h > 0
            v = 90
            u = Aim(2.0*(x*y+w*z),1.0-2.0*(x*x+z*z))+t
        Else
            v = -90
            u = Aim(-2.0*(x*y+w*z),1.0-2.0*(x*x+z*z))-t
        EndIf
    Else
        u = Aim(2.0*(y*z-w*x),1.0-2.0*(x*x+y*y))
        v = Math.Asin(h)
        t = Aim(2.0*(x*y-w*z),1.0-2.0*(y*y+z*z))
    EndIf
    ; Choose the equivalent orientation closer to the previous rotation.
    Float du = Wrap(u-a[6])
    Float dv = Wrap(v-a[16])
    Float dt = Wrap(t-a[17])
    If du*du+dt*dt > 32400.0
        Float b = Wrap(180.0-v-a[16])
        Float c = Wrap(du+180)
        Float d = Wrap(dt+180)
        If c*c+b*b+d*d < du*du+dv*dv+dt*dt
            du = c
            dv = b
            dt = d
        EndIf
    EndIf
    a[6] = Wrap(a[6]+du)
    a[16] = Wrap(a[16]+dv)
    a[17] = Wrap(a[17]+dt)
EndFunction

; At any orientation, only the lowest tip can support the hub. Offsets are
; fractions of the core radius. The final offset is the optional outer coat.
Float Function Support(Float[] a, Float r, Float[] arms, Float[] offset, Float[] nx, Float[] ny, Float[] nz) Global
    Float w = a[18]
    Float x = a[19]
    Float y = a[20]
    Float z = a[21]
    Float downX = 2.0*(w*y-x*z)
    Float downY = -2.0*(w*x+y*z)
    Float downZ = 2.0*(x*x+y*y)-1.0
    Float supportZ = r*(1.0+offset[20])
    Int n = 0
    While n < 20
        Float h = arms[n]
        If h > 0
            Float below = nx[n]*downX + ny[n]*downY + nz[n]*downZ
            If below > 0.45
                Float depth = below*r*(offset[n]+h)
                If depth > supportZ
                    supportZ = depth
                EndIf
            EndIf
        EndIf
        n += 1
    EndWhile
    If supportZ > 1.72*r
        Return 0.72*r
    EndIf
    Return supportZ-r
EndFunction

; Both palm targets are computed by pose/build_pose.py for the 17% rig.
; Estimate the near side of a sphere at the actual height of the hand.
Float Function PalmDistance(Float shellRadius, Bool raised, Float lift) Global
    Float handX = 2.018
    Float handY = 8.116
    Float handZ = 12.227
    If raised
        handX = 2.285
        handY = 9.081
        handZ = 17.709
    EndIf
    Float z = handZ - shellRadius - 0.6 - lift
    Float q = shellRadius*shellRadius - z*z - handX*handX
    If q < 0.0
        q = 0.0
    EndIf
    Float d = handY + Math.Sqrt(q) - 0.07
    If shellRadius > 20
        Float hatZ = 22.0 - shellRadius - lift
        Float near = shellRadius*shellRadius - hatZ*hatZ
        If near > 0
            Float cap = Math.Sqrt(near) + 1.8
            If d < cap
                d = cap
            EndIf
        EndIf
    EndIf
    Return d
EndFunction

; Keep a tiny ball close to the hands when an object acts as a foot.
; A steep tip can lift the entire ball beyond the pilot's reach. Limit
; the change there and blend it away before the furniture and car tiers.
Float Function LiftReach(Float flat, Float r, Float lift, Bool raised) Global
    If lift <= 0.0 || r >= 42.0 || flat <= 0
        Return flat
    EndIf
    Float target = PalmDistance(r,raised,lift)
    Float limit = 0.22*r
    If limit > 4.2
        limit = 4.2
    EndIf
    If target < flat - limit
        target = flat - limit
    ElseIf target > flat + limit
        target = flat + limit
    EndIf
    If target < flat && target < r+4.0
        If flat < r+4.0
            Return flat
        EndIf
        target = r+4.0
    EndIf
    If r > 25.0
        target = flat + (target-flat)*(42.0-r)/17.0
    EndIf
    Return target
EndFunction

; Keep the side facing the pilot and the top of the pile through a door.
; Only the new heading changes. No travel distance, velocity or jump carries.
Function CarryRotation(Float[] oldFrame, Float[] a) Global
    If !oldFrame || oldFrame.Length < 22
        Return
    EndIf
    Float w = oldFrame[18]
    Float x = oldFrame[19]
    Float y = oldFrame[20]
    Float z = oldFrame[21]
    Float size2 = w*w+x*x+y*y+z*z
    If size2 < 0.00001
        Return
    EndIf
    Float half = Wrap(oldFrame[5]-a[5])*0.5
    Float inv = 1.0/Math.Sqrt(size2)
    Float c = Math.Cos(half)*inv
    Float s = Math.Sin(half)*inv
    a[18] = c*w-s*z
    a[19] = c*x-s*y
    a[20] = c*y+s*x
    a[21] = c*z+s*w
    WriteAngles(a)
EndFunction

Function Start(Float[] a, Float[] s, Float px, Float py, Float heading, Float reach, Float r) Global
    s[0] = px
    s[1] = py
    s[2] = heading
    s[10] = reach
    s[11] = r
    a[22] = px
    a[23] = py
    If a[18] == 0 && a[19] == 0 && a[20] == 0 && a[21] == 0
        a[18] = Math.Cos(heading*0.5)
        a[21] = -Math.Sin(heading*0.5)
        a[6] = 0
        a[16] = 0
        a[17] = heading
    EndIf
EndFunction

; World displacement (dx,dy,0) rolls about (-dy,dx,0). The product is applied
; in world order, so strafing and turning also carry the previous contact points.
Function Rotate(Float[] a, Float dx, Float dy, Float r) Global
    Float dist = Math.Sqrt(dx*dx+dy*dy)
    If dist < 0.0002
        Return
    EndIf
    Float degrees = dist*57.29578/(r+a[9])
    If degrees > 152
        degrees = 152
    EndIf
    Float co = Math.Cos(degrees*0.5)
    Float sn = Math.Sin(degrees*0.5)/dist
    Float ax = -dy*sn
    Float ay = dx*sn
    Float w = a[18]
    Float x = a[19]
    Float y = a[20]
    Float z = a[21]
    Float qw = co*w-ax*x-ay*y
    Float qx = co*x+ax*w+ay*z
    Float qy = co*y+ay*w-ax*z
    Float qz = co*z+ax*y-ay*x
    Float inv = 1.0/Math.Sqrt(qw*qw+qx*qx+qy*qy+qz*qz)
    a[18] = qw*inv
    a[19] = qx*inv
    a[20] = qy*inv
    a[21] = qz*inv
    WriteAngles(a)
EndFunction

; Sizes affect the time constants, never the player's base input settings.
; A damped steering response moves the center around the pilot on a constant
; radius arc; reversing does not flip the mesh through the pilot.
Function Step(Float[] a, Float[] s, Float[] arms, Float[] offset, Float[] nx, Float[] ny, Float[] nz, Float px, Float py, Float floorHeight, Float aimZ, Float reach, Float r, Float dt, Bool raised) Global
    If dt < 0.016
        dt = 0.016
    ElseIf dt > 0.42
        dt = 0.42
    EndIf
    Float size = r/(r+52.0)
    Float tau = 0.041 + 0.112*size
    Float turn = Wrap(aimZ-s[2])
    Float omega = (s[3]*tau*tau+turn*dt)/((tau+dt)*(tau+dt))
    Float advance = omega*dt
    If advance > 67.0
        advance = 67.0
    ElseIf advance < -67.0
        advance = -67.0
    EndIf
    If turn*turn < 0.0025 && omega*omega < 0.25
        advance = turn
        omega = 0
    EndIf
    s[2] = Wrap(s[2]+advance)
    s[3] = omega
    Float faceX = Math.Sin(s[2])
    Float faceY = Math.Cos(s[2])
    Float ux = px-s[0]
    Float uy = py-s[1]
    Float warpLimit = 440.0 + 3.2*r
    Bool warp = ux*ux+uy*uy > warpLimit*warpLimit
    If warp
        s[4] = 0
        s[5] = 0
        s[6] = 0
        s[7] = 0
        s[8] = 0
        s[9] = 0
        ux = 0
        uy = 0
    EndIf
    ; A low-pass velocity comparison isolates the impulse caused by a turn,
    ; stop or reversal. Constant-speed travel recenters on the hands.
    Float delay = 0.063+0.183*size
    Float retention = delay/(delay+dt)
    Float vx = (delay*s[4]+ux)/(delay+dt)
    Float vy = (delay*s[5]+uy)/(delay+dt)
    Float ox = (s[6]+vx*dt-ux)*retention
    Float oy = (s[7]+vy*dt-uy)*retention
    Float along = ox*faceX+oy*faceY
    Float across = ox*faceY-oy*faceX
    Float inward = 0.045*r+0.35
    Float outward = 0.18*r+0.90
    Float side = 0.25*r+1.1
    If along < -inward
        along = -inward
    ElseIf along > outward
        along = outward
    EndIf
    If across > side
        across = side
    ElseIf across < -side
        across = -side
    EndIf
    ox = along*faceX+across*faceY
    oy = along*faceY-across*faceX
    If ox*ox+oy*oy < 0.0004
        ox = 0
        oy = 0
    EndIf
    Float travelX = ux+ox-s[6]+s[10]*(faceX-a[3])
    Float travelY = uy+oy-s[7]+s[10]*(faceY-a[4])
    Float inertia = 0.049+0.128*size
    s[8] = (inertia*s[8]+travelX)/(inertia+dt)
    s[9] = (inertia*s[9]+travelY)/(inertia+dt)
    If !warp && s[8]*s[8]+s[9]*s[9] > 0.01
        Rotate(a,s[8]*dt,s[9]*dt,r)
    Else
        s[8] = 0.0
        s[9] = 0.0
    EndIf
    Float up = Support(a,r,arms,offset,nx,ny,nz)
    If up < a[9]
        up = (up*dt+a[9]*0.075)/(dt+0.075)
    EndIf
    If up < 0.025
        up = 0
    EndIf
    Float drift2 = ox*ox+oy*oy
    If drift2 > a[12]*a[12]
        a[12] = Math.Sqrt(drift2)
    EndIf
    If up > a[10]
        a[10] = up
    EndIf
    ; Fit only the horizontal center. This correction must never contribute
    ; to travelX/Y or the quaternion. A resting ball cannot roll itself.
    Float grip = reach
    If up > 0.0 && r < 42.0
        grip = LiftReach(reach,r,up,raised)
    EndIf
    a[0] = px+grip*faceX+ox
    a[1] = py+grip*faceY+oy
    a[2] = floorHeight+r+0.6+up
    a[3] = faceX
    a[4] = faceY
    a[5] = s[2]
    a[8] = floorHeight
    a[9] = up
    a[11] = Wrap(aimZ-s[2])
    a[13] = (s[8]*faceX+s[9]*faceY)*57.29578/(r+up)
    a[14] = s[8]*faceY-s[9]*faceX
    a[15] = aimZ
    a[22] = px
    a[23] = py
    s[0] = px
    s[1] = py
    s[4] = vx
    s[5] = vy
    s[6] = ox
    s[7] = oy
    s[10] = reach
    s[11] = r
EndFunction

; Predict only the next short interval of a measured jump. Use the last two
; foot heights to estimate vertical speed. The course and sweep keep the true
; height. Only the visible mover gets this limited lead.
Float Function JumpLead(Float foot, Float previous, Float ground, Float dt, Float r) Global
    Float up = foot-ground
    Float delta = foot-previous
    If up <= 2.5 || up > 340.0 || dt < 0.026 || dt > 0.265 || delta*delta > 32400.0
        Return 0.0
    EndIf
    Float ahead = 0.95*dt + 0.018
    If ahead > 0.142
        ahead = 0.142
    EndIf
    Float speed = delta/dt
    If speed > 795.0
        speed = 795.0
    ElseIf speed < -795.0
        speed = -795.0
    EndIf
    Float lead = ahead*(speed-470.0*(dt+ahead))
    ; A takeoff partway through a frame underestimates the initial speed.
    ; Bound the extra lead by the actual rise, including on a short step.
    If previous-ground <= 2.5 && previous-ground >= -2.5 && up > 4.0 && up < 110.0
        Float first = ahead*(427.0 + 0.46*r - 0.94*up - 470.0*ahead)
        If first > 2.1*up
            first = 2.1*up
        EndIf
        If first > lead
            lead = first
        EndIf
    EndIf
    ; Tiny changes on a step, or an aborted jump, must not invent a fall.
    If delta*delta < 1.0
        Return 0.0
    ElseIf lead < -up
        Return -up
    ElseIf lead > 88.0
        Return 88.0
    ElseIf lead < -106.0
        Return -106.0
    EndIf
    Return lead
EndFunction

; Shared drive state. 0 heading, 1 active, 2..5 buttons, 6 signed speed,
; 7 yaw rate, 8 braking dwell, 9 steps, 10 seconds, 11 course type,
; 12 jump request, 13 takeoff height, 14 flight, 15 time advance, 16..17 diagnostics.
Float Function AdvanceWheel(Float[] k, Float r, Float elapsed) Global
    Float dt = elapsed
    k[24] += 1.0
    k[18] += dt
    If dt > k[23]
        k[23] = dt
    EndIf
    If dt <= 0.0
        k[20] += 1.0
        ; More than one update can share a clock sample. Borrow at
        ; most two short steps and repay them on the next fresh sample.
        If k[15] >= 0.032
            k[16] = 0.0
            Return 0.0
        EndIf
        dt = 0.016
        k[15] += dt
    ElseIf k[15] > 0.0
        If k[15] >= dt
            k[15] -= dt
            k[16] = 0.0
            Return 0.0
        EndIf
        dt -= k[15]
        k[15] = 0.0
    EndIf
    If dt > 2.0
        k[6] = 0.0
        k[7] = 0.0
        dt = 0.05
    ElseIf dt > 0.34
        k[19] += 1.0
        dt = 0.34
    EndIf
    k[9] += 1.0
    k[10] += dt
    k[16] = dt
    Float mass = r/370.0
    If mass > 1.0
        mass = 1.0
    EndIf
    Float turn = k[5]-k[4]
    k[28] += dt*k[4]
    k[29] += dt*k[5]
    Float pending = k[30]
    If pending > 0.14
        pending = 0.14
    ElseIf pending < -0.14
        pending = -0.14
    EndIf
    k[30] -= pending
    k[25] += dt*turn+pending
    k[27] += dt*(k[2]-k[3])
    Float sensitivity = 134.0 - mass*30.0 - 14.0*Math.Abs(k[6])
    Float target = turn*sensitivity
    Float prev = k[7]
    Float delay = 0.062 + 0.043*mass
    k[7] += (target-prev)*dt/(delay+dt)
    If turn == 0.0 && Math.Abs(k[7]) < 0.45
        k[7] = 0.0
    EndIf
    k[0] += target*dt + delay*(prev-k[7]) + sensitivity*pending
    If k[0] < 0.0
        k[0] += 360.0
    ElseIf k[0] >= 360.0
        k[0] -= 360.0
    EndIf
    Float goal = k[2]-k[3]
    Float rate = 1.86-0.54*mass
    If goal > 0.0
        rate = 2.60-0.72*mass
    ElseIf goal < 0.0
        rate = 1.90
        goal = -0.59
    EndIf
    If goal*k[6] < 0.0 || (k[2] > 0.0 && k[3] > 0.0)
        rate = 4.45
        goal = 0.0
        k[8] = 0.10
    ElseIf k[8] > 0.0
        k[8] -= dt
        goal = 0.0
    EndIf
    Float change = rate*dt
    Float old = k[6]
    If goal > old+change
        k[6] += change
    ElseIf goal < old-change
        k[6] -= change
    Else
        k[6] = goal
    EndIf
    Float speed = 89.0 + 2.85*r
    If speed > 785.0
        speed = 785.0
    ElseIf k[11] < 0.0 && speed > 112.0
        speed = 112.0
    EndIf
    Float stride = 0.5*(old+k[6])*dt*speed
    k[17] += Math.Abs(stride)
    Return stride
EndFunction
