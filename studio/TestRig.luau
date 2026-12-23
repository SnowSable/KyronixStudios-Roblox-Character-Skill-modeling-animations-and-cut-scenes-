-- Run under the Luau CLI. Synthetic graph tests, no live services.
local rig=require("./Rig")
local function fixture(art)
 local nodes,parts,joints={},{},{}
 local model={kind=art and "R15" or "R6"}
 function model:FindFirstChild(name) return parts[name] end
 function model:FindFirstChildOfClass() return {RigType={Name=self.kind}} end
 function model:GetChildren() return nodes end
 function model:GetDescendants() return joints end
 local function make(class,name)
  return {Name=name,IsA=function(_,c) return c==class end}
 end
 local function link(name,parent)
  local p=make("BasePart",name)
  parts[name]=p
  table.insert(nodes,p)
  if parent then
   local j=make(art and "AnimationConstraint" or "Motor6D",name)
   j.Enabled=true
   if art then
    j.Attachment0={Parent=parts[parent]}
    j.Attachment1={Parent=p}
   else j.Part0=parts[parent] j.Part1=p end
   table.insert(joints,j)
  end
 end
 link("HumanoidRootPart")
 local base=art and "LowerTorso" or "Torso"
 local chest=art and "UpperTorso" or "Torso"
 link(base,"HumanoidRootPart")
 if art then link(chest,base) end
 link("Head",chest)
 for _,s in {"Left","Right"} do
  if art then
   link(s.."UpperLeg",base) link(s.."LowerLeg",s.."UpperLeg") link(s.."Foot",s.."LowerLeg")
   link(s.."UpperArm",chest) link(s.."LowerArm",s.."UpperArm") link(s.."Hand",s.."LowerArm")
  else link(s.." Arm",chest) link(s.." Leg",base) end
 end
 table.insert(nodes,make("Accessory","Coat"))
 return model,joints,nodes
end
for _,art in {true,false} do
 local model,joints,nodes=fixture(art)
 local kind,_,extras=rig.inspect(model)
 assert(kind==model.kind and extras[1]=="Coat")
 model.kind="wrong" assert(not pcall(rig.inspect,model)) model.kind=kind
 joints[1].Enabled=false assert(not pcall(rig.inspect,model)) joints[1].Enabled=true
 table.insert(joints,joints[1]) assert(not pcall(rig.inspect,model)) table.remove(joints)
 table.insert(nodes,nodes[1]) assert(not pcall(rig.inspect,model))
end
print("PASS rig graph, extras, conflicts, missing and duplicate edges and duplicate parts")
