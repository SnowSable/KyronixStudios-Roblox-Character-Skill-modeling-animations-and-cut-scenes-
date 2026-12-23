-- Local preview on dedicated fitted doubles. No asset publication or runtime animation IDs.
-- Pass the role->Model, role->KeyframeSequence and optional prop->Model dictionaries.
local RunService = game:GetService("RunService")
local manifest = require(script.Parent.Manifest)

local function interval(rows,t)
    local a,b=1,#rows
    while b-a>1 do
        local m=math.floor((a+b)*.5)
        if rows[m][1]<=t then a=m else b=m end
    end
    return rows[a],rows[b],math.clamp((t-rows[a][1])/(rows[b][1]-rows[a][1]),0,1)
end

local function prepare(actor,sequence,name,origin)
    assert(actor:IsA("Model") and sequence:IsA("KeyframeSequence"), "Pass fitted model and matching KeyframeSequence")
    local root=assert(actor:FindFirstChild("HumanoidRootPart"))
    assert(root.Anchored,"Use isolated anchored preview rigs")
    local joints={}
    for _,v in actor:GetDescendants() do
        if v:IsA("Motor6D") and v.Part1 then
            assert(joints[v.Part1.Name]==nil, "Ambiguous bone")
            joints[v.Part1.Name]={joint=v,rest=v.C0}
        end
    end
    local keys={}
    for _,key in sequence:GetKeyframes() do
        local poses={}
        for _,p in key:GetDescendants() do
            if p:IsA("Pose") and p.Name~="HumanoidRootPart" then
                assert(joints[p.Name],"Missing bone "..p.Name)
                poses[p.Name]=p.CFrame
            end
        end
        for n in joints do assert(poses[n],"Missing key for "..n) end
        table.insert(keys,{key.Time,poses})
    end
    table.sort(keys,function(x,y) return x[1]<y[1] end)
    local path=require(script.Parent["Travel_"..name])
    assert(#keys==#path and #keys>=2,"Incorrect track")
    for i,key in keys do assert(math.abs(key[1]-path[i][1])<.00001,"Incorrect track time") end
    local rest=root.CFrame
    local base=origin*CFrame.new(table.unpack(manifest.base[name]))
    return function(t)
        if not t then
            if root.Parent then root.CFrame=rest end
            for _,j in joints do if j.joint.Parent then j.joint.C0=j.rest end end
            return
        end
        assert(root.Parent and actor.Parent,"Actor removed")
        local a,b,u=interval(keys,t)
        for n,j in joints do j.joint.C0=j.rest*a[2][n]:Lerp(b[2][n],u) end
        local s,e,v=interval(path,t)
        root.CFrame=base*CFrame.new(Vector3.new(s[2],s[3],s[4]):Lerp(Vector3.new(e[2],e[3],e[4]),v))
    end
end

return function(actors,sequences,options)
    local o=options or {}
    local origin=o.origin or CFrame.identity
    local drive,frames,props={},{},{}
    for name in manifest.roles do drive[name]=prepare(actors[name],sequences[name],name,origin) end
    for i=1,manifest.parts do
        for _,row in require(script.Parent["Frames"..i]) do table.insert(frames,row) end
    end
    for index,name in manifest.props do
        local obj=o.props and o.props[name]
        if obj then props[index]={model=obj,rest=obj:GetPivot()} end
    end
    local wind={}
    if o.runWind and RunService:IsClient() then
        local Wind=require(script.Parent.SprintWind)
        for role,markers in manifest.roles do
            if o.runWind[role] then
                local size=if type(o.runWind[role])=="number" then o.runWind[role] else 1
                wind[role]=Wind.new(actors[role].HumanoidRootPart,size,markers,require(script.Parent["Travel_"..role]))
            end
        end
    end
    if o.combatAccents and script.Parent:FindFirstChild("CombatAccents") then
        wind.CombatFX=require(script.Parent.CombatAccents)(actors,origin)
    end
    local cam=o.camera
    local oldType,oldFrame,oldFOV,oldFocus
    if cam then oldType,oldFrame,oldFOV,oldFocus=cam.CameraType,cam.CFrame,cam.FieldOfView,cam.Focus end
    local connection,done
    local function stop()
        if done then return end
        done=true
        if connection then connection:Disconnect() end
        for _,brush in wind do brush.stop() end
        for _,fn in drive do fn(nil) end
        for _,p in props do if p.model.Parent then p.model:PivotTo(p.rest) end end
        if cam and cam.Parent then
            cam.CFrame,cam.Focus,cam.FieldOfView,cam.CameraType=oldFrame,oldFocus,oldFOV,oldType
        end
    end
    local function seek(time)
        if done then return end
        local t=math.clamp(time,0,manifest.duration)
        for _,fn in drive do fn(t) end
        for _,brush in wind do brush.sample(t) end
        local a,b,u=interval(frames,t)
        local function pose(n,w)
            return origin*CFrame.new(table.unpack(a[n])):Lerp(CFrame.new(table.unpack(b[n])),w)
        end
        for i,p in props do p.model:PivotTo(pose(4+i,u)) end
        if cam then
            local w=if a[2]==b[2] or u==1 then u else 0
            cam.CameraType=Enum.CameraType.Scriptable
            cam.CFrame=pose(4,w)
            cam.Focus=cam.CFrame*CFrame.new(0,0,-12)
            cam.FieldOfView=a[3]+(b[3]-a[3])*w
        end
    end
    local function update(t)
        local ok,err=pcall(seek,t)
        if not ok then stop() error(err) end
    end
    local elapsed=0
    update(0)
    if not o.manual then
        -- The first dt can include synchronous character and key preparation.
        -- Present pose zero for the first tick and count only full playback intervals.
        local started=false
        connection=RunService.Heartbeat:Connect(function(dt)
            if not started then started=true return end
            elapsed+=dt*(o.speed or 1)
            if elapsed>manifest.duration then stop() else update(elapsed) end
        end)
    end
    return {stop=stop,seek=update,duration=manifest.duration}
end
