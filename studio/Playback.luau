-- Bind a loaded track before playing. Position changes only through a caller-owned controller.
local Playback={}
local Run=game:GetService("RunService")
function Playback.at(path,t)
 if #path==0 then return Vector3.zero end
 if #path==1 then return Vector3.new(path[1][2],path[1][3],path[1][4]) end
 local i,hi=1,#path
 while hi-i>1 do
  local mid=math.floor((i+hi)/2)
  if path[mid][1]<=t then i=mid else hi=mid end
 end
 local a,b=path[i],path[i+1]
 local alpha=math.clamp((t-a[1])/(b[1]-a[1]),0,1)
 return Vector3.new(a[2],a[3],a[4]):Lerp(Vector3.new(b[2],b[3],b[4]),alpha)
end
function Playback.start(track,clip,options)
 local o=options or {}
 if o.actor and clip.rig then
  local kind=require(script.Parent.Rig).inspect(o.actor)
  assert(kind==clip.rig,"Clip rig and actor disagree")
 end
 assert(clip.owner=="controller" or not o.move,"Travel is already baked")
 local links,handles={},{}
 local alive=true
 local wind
 if o.runWind==true and Run:IsClient() then
  local root=o.root or (o.actor and o.actor:FindFirstChild("HumanoidRootPart"))
  wind=require(script.Parent.SprintWind).new(root,o.windScale,clip.markers,clip.path)
  table.insert(handles,wind)
 end
 local function connect(signal,f) table.insert(links,signal:Connect(f)) end
 local function stop()
  if not alive then return end
  alive=false
  for _,c in links do c:Disconnect() end
  if track.IsPlaying then track:Stop(.07) end
  for _,h in handles do if type(h)=="table" and h.stop then h.stop() end end
  if o.release then o.release() end
 end
 for name in clip.markers do
  connect(track:GetMarkerReachedSignal(name),function()
   if not alive then return end
   if o.cue then o.cue(name,track.TimePosition) end
   local fx=o.effects and o.effects[name]
   if fx and o.timeline and Run:IsClient() then
    local handle=o.timeline.play(fx.spec,fx.origin(),fx.options or {})
    if handle then table.insert(handles,handle) end
   end
  end)
 end
 connect(track.Stopped,stop)
 if o.actor then connect(o.actor.Destroying,stop) end
 if wind or (o.move and #clip.path>0) then
  local previous,travel=nil,Vector3.zero
  local duration=clip.duration or (#clip.path>0 and clip.path[#clip.path][1]) or 0
  local cycle=Playback.at(clip.path,duration)-Playback.at(clip.path,0)
  local function tick()
   local t=track.TimePosition
   if wind then wind.sample(t) end
   if o.move and #clip.path>0 then
    -- The controller receives displacement from the original start, including complete cycles.
    if previous and clip.loop and track.Looped then
     if t<previous-duration*.5 and track.Speed>=0 then travel+=cycle end
     if t>previous+duration*.5 and track.Speed<0 then travel-=cycle end
    end
    previous=t
    if o.move(travel+Playback.at(clip.path,t))==false then stop() end
   end
  end
  connect(Run.Heartbeat,function()
   if not alive then return end
   local ok,err=pcall(tick)
   if not ok then stop() error(err) end
  end)
 end
 local ok,err=pcall(function() track:Play(.035,1,o.speed or 1) end)
 if not ok then stop() error(err) end
 return stop
end
return Playback