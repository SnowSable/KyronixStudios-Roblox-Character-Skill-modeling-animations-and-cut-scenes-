-- Pure state machine. Advance on a server clock for gameplay. Cue events are cosmetic on clients.
local Combo={}
function Combo.new(allowed,emit)
 local self={running=nil,allowed=allowed}
 function self:cancel()
  self.running=nil
  self.buffer=nil
  self.events={}
 end
 function self:start(key,now)
  local spec=self.allowed[key]
  if not spec then return false end
  if self.running then
   local m=self.running.markers
   if m.Buffer and now-self.started>=m.Buffer and now-self.started<self.running.duration then
    self.buffer=key
    return true
   end
   return false
  end
  self.running=spec
  self.key=key
  self.started=now
  self.events={}
  for name,t in spec.markers do table.insert(self.events,{time=t,name=name}) end
  table.sort(self.events,function(a,b) return a.time<b.time or a.time==b.time and a.name<b.name end)
  return true
 end
 function self:step(now)
  if not self.running then return end
  local t=now-self.started
  while self.events[1] and t>=self.events[1].time do
   local event=table.remove(self.events,1)
   emit(self.key,event.name)
   if not self.running then return end
  end
  local m=self.running.markers
  if t>=self.running.duration or (self.buffer and m.Cancel and t>=m.Cancel) then
   local key=self.buffer
   self:cancel()
   if key then self:start(key,now) end
  end
 end
 return self
end
return Combo