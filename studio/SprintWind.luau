-- Optional local white brush accents for Sprint. Does not touch any limb, track or camera.
local Run = game:GetService("RunService")
local Wind = {}

-- Front and rear coordinates are along the local Z axis. Y is relative to the root.
-- The outer curl reaches across the body while the heel strokes stay close to the floor.
local strokes = {
    {1.7, -2.35,  .35, 2.46,  .72, .81, .42},
    {1.7, -1.71,  .17, 2.81, 1.06, .85, .11},
    {1.6, -2.70,  .56, 1.71,  .21, .74, .07},
    {1.3, -1.66, -.14, 1.96,  .48, .91, .15},
    {1.1, -1.90, -.70,  .46, -.46, .35, .26},
    {1.1, -1.59,-1.04,  .61, -.86, .35, .14},
    {1.1,  -.55, -.82, 2.12,-1.06, .35, .23},
    {1.1,  -.33,-1.24, 1.82,-1.45, .35, .14},
    { .9, -2.47,-1.76, 2.54,-1.42, .58, .15},
    { .8, -1.63,-1.94, 2.05,-1.74, .43, .06},
}
local fade = NumberSequence.new({
    NumberSequenceKeypoint.new(0,1),
    NumberSequenceKeypoint.new(.16,.26),
    NumberSequenceKeypoint.new(.43,.03),
    NumberSequenceKeypoint.new(.84,.38),
    NumberSequenceKeypoint.new(1,1),
})

function Wind.new(root, scale, markers, path)
    assert(Run:IsClient(), "Use sprint wind on the viewing client")
    assert(root and root:IsA("BasePart"), "Choose a heading-aligned root part")
    scale = scale or 1
    assert(scale > 0 and scale < math.huge, "Expected a positive size")
    local alive = true
    local shapes = {}
    local function pin(x,y,z,slope)
        local p = Instance.new("Attachment")
        p.Name = "SprintWindPin"
        p.Position = Vector3.new(x,y,z) * scale
        p.Axis = Vector3.new(0,slope,1).Unit
        p.SecondaryAxis = Vector3.new(1,0,0)
        p.Parent = root
        return p
    end
    local function build()
        for _,row in strokes do
            local x,z0,y0,z1,y1,dip,width = table.unpack(row)
            local dz = z1-z0
            local s0,s1 = (y1-y0-4*dip)/dz, (y1-y0+4*dip)/dz
            local a,b = pin(-x,y0,z0,s0),pin(-x,y1,z1,s1)
            local beam = Instance.new("Beam")
            beam.Name = "SprintWind"
            beam.Enabled = false
            beam.Attachment0,beam.Attachment1 = a,b
            beam.FaceCamera = true
            beam.Segments = 14
            beam.CurveSize0 = scale*dz*math.sqrt(1+s0*s0)/3
            beam.CurveSize1 = scale*dz*math.sqrt(1+s1*s1)/3
            beam.LightEmission = .92
            beam.LightInfluence = 0
            beam.Color = ColorSequence.new(Color3.fromRGB(216,241,255), Color3.new(1,1,1))
            beam.Transparency = fade
            beam.Parent = a
            table.insert(shapes, {beam, a, b, width*scale, a.Position, b.Position, a.Axis, b.Axis})
        end
    end
    local cues = {}
    for name,time in markers do
        if string.match(name,"^Exchange_[RL]%d+$") then
            local yaw = 0
            if path and #path > 1 then
                local lo,hi = 1,#path
                while hi-lo>1 do
                    local m = math.floor((lo+hi)*.5)
                    if path[m][1] <= time then lo = m else hi = m end
                end
                local a,b = path[lo],path[hi]
                local dx,dz = b[2]-a[2],b[4]-a[4]
                if dx*dx+dz*dz > 1e-10 then yaw = math.atan2(-dx,-dz) end
            end
            table.insert(cues,{time,if string.sub(name,10,10)=="R" then 1 else -1,CFrame.Angles(0,yaw,0)})
        end
    end
    table.sort(cues,function(a,b) return a[1]<b[1] end)
    local visible = false
    local function stop()
        if not alive then return end
        alive = false
        for _,r in shapes do
            r[2]:Destroy()
            r[3]:Destroy()
        end
        table.clear(shapes)
    end
    local function sample(time)
        if not alive or #cues==0 then return end
        if not root.Parent then stop() return end
        local a,b = 1,#cues
        while b-a>1 do
            local m = math.floor((a+b)*.5)
            if cues[m][1]<=time then a=m else b=m end
        end
        local hit = if math.abs(time-cues[a][1])<=math.abs(time-cues[b][1]) then cues[a] else cues[b]
        local age = (time-hit[1])*30
        if age <= -1.18 or age >= 1.47 then
            if visible then
                for _,r in shapes do r[1].Enabled=false end
                visible=false
            end
            return
        end
        if #shapes == 0 then build() end
        visible = true
        local side,turn = hit[2],hit[3]
        local fadeRate = if age<0 then .84 else .68
        local strength = math.max(0,1-math.abs(age)*fadeRate)^1.18
        local drift = Vector3.new(0,.10*age,.37*age)*scale
        for _,r in shapes do
            local beam,p,q,w,m,n = table.unpack(r)
            p.Position = turn:VectorToWorldSpace(Vector3.new(m.X*side,m.Y,m.Z)+drift)
            q.Position = turn:VectorToWorldSpace(Vector3.new(n.X*side,n.Y,n.Z)+drift)
            p.Axis=turn:VectorToWorldSpace(r[7])
            q.Axis=turn:VectorToWorldSpace(r[8])
            beam.Width0=w*strength
            beam.Width1=beam.Width0*.21
            beam.Enabled=true
        end
    end
    return {sample=sample, stop=stop}
end

return Wind
