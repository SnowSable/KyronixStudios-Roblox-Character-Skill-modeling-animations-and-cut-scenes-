-- Local preview. The actor owns the pose, the take owns time, this module owns only its added instances.
return function(actors,origin)
    local cues=require(script.Parent.AccentSchedule)
    local owned,lines,lights,sparks={},{},{},{}
    local function make(kind,parent)
        local v=Instance.new(kind)
        v.Name="CombatAccent"
        v.Parent=parent
        table.insert(owned,v)
        return v
    end
    local gold=Color3.fromRGB(255,164,19)
    local ivory=Color3.fromRGB(255,247,164)
    local function burst(parent)
        local p=make("ParticleEmitter",parent)
        p.Enabled=false
        p.Texture="rbxasset://textures/particles/sparkles_main.dds"
        p.Color=ColorSequence.new(ivory,gold)
        p.Size=NumberSequence.new(.47,0)
        p.LightEmission=1
        p.LightInfluence=0
        p.Lifetime=NumberRange.new(.07,.21)
        p.Speed=NumberRange.new(12,41)
        p.SpreadAngle=Vector2.new(180,180)
        p.Drag=5
        return p
    end
    for _,model in actors do
        local root=model.HumanoidRootPart
        local h=make("Highlight",model)
        h.Adornee=model
        h.OutlineColor=ivory
        h.FillColor=gold
        h.FillTransparency=.93
        h.DepthMode=Enum.HighlightDepthMode.Occluded
        local l=make("PointLight",root)
        l.Range=9
        l.Color=gold
        table.insert(lights,l)
        local a=make("Attachment",root)
        local b=make("Attachment",root)
        a.Position=Vector3.new(0,1.25,0)
        b.Position=Vector3.new(0,-1.35,0)
        local tr=make("Trail",root)
        tr.Attachment0=a
        tr.Attachment1=b
        tr.FaceCamera=true
        tr.Lifetime=.115
        tr.Color=ColorSequence.new(ivory,gold)
        tr.LightEmission=1
        tr.WidthScale=NumberSequence.new(.78,0)
        tr.Transparency=NumberSequence.new(.26,1)
        tr.Enabled=false
        table.insert(lines,tr)
        local p=burst(root)
        p.Speed=NumberRange.new(3,8)
        p.Lifetime=NumberRange.new(.12,.29)
        p.SpreadAngle=Vector2.new(22,22)
        p.Rate=64
        p.LockedToPart=true
        p.Enabled=true
        table.insert(sparks,p)
    end
    local socket=make("Attachment",workspace.Terrain)
    local spray=burst(socket)
    local beams={}
    for _,record in cues.energy or {} do
        local start=make("Attachment",workspace.Terrain)
        local finish=make("Attachment",workspace.Terrain)
        local charge=make("PointLight",start)
        charge.Color=gold
        charge.Range=8
        charge.Enabled=false
        local glow=make("Beam",start)
        glow.Attachment0=start
        glow.Attachment1=finish
        glow.Enabled=false
        glow.FaceCamera=true
        glow.LightEmission=1
        glow.Color=ColorSequence.new(ivory,gold)
        glow.Transparency=NumberSequence.new(.06)
        table.insert(beams,{record,start,finish,glow,charge})
    end
    local last=-1
    local function sample(t)
        for _,row in beams do
            local record,start,finish,glow,charge=table.unpack(row)
            local points=record.samples
            local live=#points>1 and t>=points[1][1] and t<=points[#points][1]
            glow.Enabled=false
            charge.Enabled=live
            if live then
                local k=2
                while k<#points and points[k][1]<t do k+=1 end
                local a,b=points[k-1],points[k]
                local u=math.clamp((t-a[1])/(b[1]-a[1]),0,1)
                local function point(i)
                    return Vector3.new(a[i],a[i+1],a[i+2]):Lerp(Vector3.new(b[i],b[i+1],b[i+2]),u)
                end
                local source=point(2)
                local delta=point(5)-source
                start.WorldPosition=origin:PointToWorldSpace(source)
                charge.Brightness=math.clamp(4+(t-record.fire)*7,.35,6)
                if t>=record.fire and delta.Magnitude>.02 then
                    finish.WorldPosition=origin:PointToWorldSpace(source+delta+delta.Unit*42)
                    glow.Width0=.55
                    glow.Width1=1.2
                    glow.Enabled=true
                end
            end
        end
        local launch=false
        for _,v in cues.rush do
            if t>=v[1] and t<v[2] then launch=true break end
        end
        local jump=t<last or t-last>.16
        if jump then
            spray:Clear()
            for _,p in sparks do p:Clear() end
        end
        for _,tr in lines do
            if jump then tr:Clear() end
            tr.Enabled=launch
        end
        local flash=0
        for _,c in cues.bursts do
            if c[1]<=t and t-c[1]<.13 then
                flash=math.max(flash,1-(t-c[1])/.13)
                if c[1]>last or jump then
                    socket.WorldPosition=origin:PointToWorldSpace(Vector3.new(c[2],c[3],c[4]))
                    spray:Emit(c[5])
                end
            end
        end
        for _,l in lights do l.Brightness=.4+flash*2.2+(launch and .55 or 0) end
        last=t
    end
    local function stop()
        for i=#owned,1,-1 do owned[i]:Destroy() end
    end
    return {sample=sample,stop=stop}
end
