-- Used by check_playback.py. Local stand-ins exercise lifecycle, time and travel only.
local function signal()
    local callbacks={}
    return {
        Connect=function(_,f)
            callbacks[f]=true
            return {Disconnect=function() callbacks[f]=nil end}
        end,
        fire=function()
            for f in callbacks do f() end
        end,
        empty=function() return next(callbacks)==nil end,
    }
end
local client=true
local heartbeat=signal()
local Run={IsClient=function() return client end,Heartbeat=heartbeat}
local game={GetService=function(_,name) assert(name=="RunService") return Run end}
local function ident(...) return {...} end
local NumberSequence, NumberSequenceKeypoint, Color3, ColorSequence={new=ident},{new=ident},{new=ident,fromRGB=ident},{new=ident}
local Vector3={}
local mt={}
function Vector3.new(x,y,z) return setmetatable({X=x,Y=y,Z=z},mt) end
function mt.__add(a,b) return Vector3.new(a.X+b.X,a.Y+b.Y,a.Z+b.Z) end
function mt.__sub(a,b) return Vector3.new(a.X-b.X,a.Y-b.Y,a.Z-b.Z) end
function mt.__mul(a,t) return Vector3.new(a.X*t,a.Y*t,a.Z*t) end
function mt.__index(a,k)
    if k=="Lerp" then return function(v,w,t) return v+(w-v)*t end end
    if k=="Unit" then return a*(1/math.sqrt(a.X^2+a.Y^2+a.Z^2)) end
    error(k)
end
Vector3.zero=Vector3.new(0,0,0)
local CFrame={Angles=function(_,a,_z)
    return {VectorToWorldSpace=function(_,v)
        return Vector3.new(v.X*math.cos(a)+v.Z*math.sin(a),v.Y,v.Z*math.cos(a)-v.X*math.sin(a))
    end}
end}
local pins,beams={},{}
local Instance={new=function(k)
    assert(k=="Attachment" or k=="Beam")
    local part={Destroy=function(p) assert(p.Parent) p.Parent=nil end}
    table.insert(if k=="Attachment" then pins else beams,part)
    return part
end}
local Wind=(function()
-- INSERT SprintWind
end)()
local script={Parent={SprintWind={}}}
local require=function(s) assert(s==script.Parent.SprintWind) return Wind end
local Playback=(function()
-- INSERT Playback
end)()
local root={Parent=true, IsA=function(_,name) return name=="BasePart" end}
local actor={Destroying=signal(), FindFirstChild=function(_,name) assert(name=="HumanoidRootPart") return root end}
local function track()
    local marks={}
    return {IsPlaying=false,TimePosition=0,Speed=1,Looped=true,Stopped=signal(),marks=marks,
        GetMarkerReachedSignal=function(_,name) marks[name]=signal() return marks[name] end,
        Play=function(self,_,_,speed) self.IsPlaying=true self.Speed=speed end,
        Stop=function(self) self.IsPlaying=false self.Stopped.fire() end}
end
local spec={owner="controller",loop=true,duration=1,path={{0,0,-.5,0},{.5,0,0,-5},{1,0,-.5,-10}},
    markers={Catch_R01=0,Exchange_R01=.22,Exchange_L02=.75,Unrelated=.33}}
local function tick(t,n) t.TimePosition=n heartbeat.fire() end
local t=track()
local value,called,count=nil,nil,0
local stop=Playback.start(t,spec,{actor=actor,move=function(v) value=v end,
    cue=function(k) called=k end, release=function() count+=1 end})
tick(t,.22)
assert(math.abs(value.Z+2.2)<1e-6 and #pins==0)
t.marks.Exchange_R01.fire()
assert(called=="Exchange_R01")
tick(t,.98)
tick(t,.02)
assert(math.abs(value.Z+10.2)<1e-6)
t.Speed=-1
tick(t,.96)
assert(math.abs(value.Z+9.6)<1e-6)
stop()
stop()
assert(count==1 and not t.IsPlaying and heartbeat.empty() and actor.Destroying.empty())
for _,s in t.marks do assert(s.empty()) end
client=false
t=track()
stop=Playback.start(t,spec,{actor=actor,runWind=true})
tick(t,.22)
stop()
assert(#pins==0)
client=true
t=track()
stop=Playback.start(t,spec,{actor=actor,runWind=true})
tick(t,.1)
assert(#pins==0)
tick(t,.22)
assert(#pins==20 and #beams==10 and beams[1].Enabled and beams[1].Width0>0)
local side=pins[1].Position.X
tick(t,.33)
assert(not beams[1].Enabled)
tick(t,.75)
assert(#pins==20 and pins[1].Position.X*side<0)
actor.Destroying.fire()
stop()
for _,p in pins do assert(p.Parent==nil) end
assert(heartbeat.empty() and actor.Destroying.empty())
t=track()
local failed=Playback.start(t,spec,{actor=actor,move=function() error("controller stopped") end})
assert(not pcall(function() tick(t,.25) end) and not t.IsPlaying and heartbeat.empty())
failed()
assert(not pcall(Playback.start,track(),{owner="pose",path={},markers={}},{move=function() end}))
print("PASS clean default, markers, both loop directions, client gating, reuse, cleanup and controller failure")
