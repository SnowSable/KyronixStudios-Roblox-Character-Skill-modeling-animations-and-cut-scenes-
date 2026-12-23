-- Studio utility. Work on a duplicate imported as individual aligned MeshParts.
local Rig = {}
local function frame(a)
 return CFrame.new(table.unpack(a))
end
function Rig.assemble(source, data, origin)
 local model = source:Clone()
 assert(model and not model:FindFirstChildWhichIsA("Humanoid",true),"Use Pieces.glb, not a live rig")
 local parts = {}
 for _,p in model:GetDescendants() do
  assert(not p:IsA("LuaSourceContainer") and not p:IsA("JointInstance") and not p:IsA("Constraint"),"Use clean pieces")
  if p:IsA("BasePart") then
   assert(not parts[p.Name] and data[p.Name],"Unexpected or duplicate part "..p.Name)
   parts[p.Name]=p
  end
 end
 local root=Instance.new("Part")
 root.Name="HumanoidRootPart"
 root.Anchored=true
 root.Transparency=1
 root.CanCollide=false
 root.CanTouch=false
 root.CanQuery=false
 root.Size=Vector3.new(2,2,1)
 root.CFrame=origin*CFrame.new(0,2.88,0)
 root.Parent=model
 parts[root.Name]=root
 for name,info in data do
  local p=assert(parts[name],name.." missing")
  p.Anchored=false
  p.Massless=true
  p.CanCollide=false
  p.CanTouch=false
  p.CanQuery=false
  p.Size=Vector3.new(table.unpack(info.size))
  p.CFrame=origin*CFrame.new(table.unpack(info.center))
 end
 for name,info in data do
  local a,b=parts[info.parent],parts[name]
  local joint=origin*frame(info.bind)
  local motor=Instance.new("Motor6D")
  motor.Name=info.motor
  motor.Part0=a
  motor.Part1=b
  motor.C0=a.CFrame:ToObjectSpace(joint)
  motor.C1=b.CFrame:ToObjectSpace(joint)
  motor.Parent=a
 end
 local ctrl=Instance.new("AnimationController")
 ctrl.Parent=model
 Instance.new("Animator",ctrl)
 model.PrimaryPart=root
 return model
end
-- Check body edges rather than counting accessory parts or scanning motor names.
local function graph(kind)
 local art=kind=="R15"
 local chest=art and "UpperTorso" or "Torso"
 local root=art and "LowerTorso" or chest
 local edges={[root]="HumanoidRootPart",Head=chest}
 if art then edges.UpperTorso=root end
 for _,side in {"Left","Right"} do
  if art then
   for _,limb in {"Arm","Leg"} do
    edges[side.."Upper"..limb]=limb=="Arm" and chest or root
    edges[side.."Lower"..limb]=side.."Upper"..limb
    edges[side..(limb=="Arm" and "Hand" or "Foot")]=side.."Lower"..limb
   end
  else
   edges[side.." Arm"]=chest
   edges[side.." Leg"]=root
  end
 end
 return edges
end
function Rig.inspect(model)
 local kind=model:FindFirstChild("LowerTorso") and "R15" or "R6"
 local edges=graph(kind)
 local humanoid=model:FindFirstChildOfClass("Humanoid")
 assert(not humanoid or humanoid.RigType.Name==kind,"Humanoid and body graph disagree")
 local parts,joints,extras={},{},{}
 local all6,all15=graph("R6"),graph("R15")
 for _,p in model:GetChildren() do
  if p:IsA("BasePart") then
   if all6[p.Name] or all15[p.Name] or p.Name=="HumanoidRootPart" then
    assert(edges[p.Name] or p.Name=="HumanoidRootPart","Mixed R6 and R15 parts")
    assert(not parts[p.Name],"Duplicate part "..p.Name)
    parts[p.Name]=p
   else table.insert(extras,p.Name) end
  elseif p:IsA("Accessory") or p:IsA("Tool") then table.insert(extras,p.Name) end
 end
 for _,j in model:GetDescendants() do
  local a,b
  if j:IsA("Motor6D") and j.Enabled then
   a,b=j.Part0,j.Part1
  elseif j:IsA("AnimationConstraint") and j.Enabled then
   a=j.Attachment0 and j.Attachment0.Parent
   b=j.Attachment1 and j.Attachment1.Parent
  end
  if b and parts[b.Name]==b then
   assert(a and parts[a.Name]==a and edges[b.Name]==a.Name,"Invalid parent for "..b.Name)
   assert(not joints[b.Name],"Duplicate active joint "..b.Name)
   joints[b.Name]=j
  end
 end
 for name in edges do assert(joints[name],"Missing active joint "..name) end
 return kind,joints,extras
end

-- Export rest joints through JSONEncode on a stationary neutral clone only.
function Rig.measure(model, floorFrame)
 local entries={}
 local kind,joints,extras=Rig.inspect(model)
 for _,j in joints do
  local a,b,l,r
  if j:IsA("Motor6D") and j.Part0 and j.Part1 then
   a,b=j.Part0,j.Part1
   l,r=a.CFrame*j.C0,b.CFrame*j.C1
  elseif j:IsA("AnimationConstraint") and j.Attachment0 and j.Attachment1 then
   a,b=j.Attachment0.Parent,j.Attachment1.Parent
   l,r=j.Attachment0.WorldCFrame,j.Attachment1.WorldCFrame
  end
  if a and b and a.Parent==model and b.Parent==model then
   local delta=l:ToObjectSpace(r)
   local _,angle=delta:ToAxisAngle()
   assert(delta.Position.Magnitude<0.01 and math.abs(angle)<0.01,"Reset the pose before measuring "..b.Name)
   assert(not entries[b.Name],"Multiple joints at "..b.Name)
   local e={parent=a.Name,bind={floorFrame:ToObjectSpace(l):GetComponents()}}
   if string.match(b.Name,"Foot$") or string.match(b.Name," Leg$") then
    e.sole={}
    for _,sx in {-0.5,0.5} do
     for _,sy in {-0.5,0.5} do
      for _,sz in {-0.5,0.5} do
       local pt=floorFrame:PointToObjectSpace(b.CFrame:PointToWorldSpace(Vector3.new(sx,sy,sz)*b.Size))
       table.insert(e.sole,{pt.X,pt.Y,pt.Z})
      end
     end
    end
   end
   e.motor=j.Name
   e.class=j.ClassName
   if j:IsA("AnimationConstraint") then
    e.kinematic=j.IsKinematic
    e.a0={j.Attachment0.CFrame:GetComponents()}
    e.a1={j.Attachment1.CFrame:GetComponents()}
   else
    e.a0={j.C0:GetComponents()}
    e.a1={j.C1:GetComponents()}
   end
   e.center={floorFrame:PointToObjectSpace(b.Position).X,floorFrame:PointToObjectSpace(b.Position).Y,floorFrame:PointToObjectSpace(b.Position).Z}
   e.size={b.Size.X,b.Size.Y,b.Size.Z}
   if b.Name:match("Hand$") or b.Name:match(" Arm$") then
    local palm=floorFrame:PointToObjectSpace(b.CFrame:PointToWorldSpace(Vector3.new(0,-b.Size.Y*.36,0)))
    e.palm={palm.X,palm.Y,palm.Z}
   end
   entries[b.Name]=e
  end
 end
 return game:GetService("HttpService"):JSONEncode(entries),kind,extras
end
return Rig