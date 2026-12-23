-- Operates on an unrigged local import. Returns an unparented pose rig.
local FittedRig = {}
local function ghost(model, name, size, cf)
    local p = Instance.new("Part")
    p.Name, p.Transparency = name, 1
    p.Anchored = name == "HumanoidRootPart"
    p.CanCollide, p.CanTouch, p.CanQuery, p.CastShadow = false, false, false, false
    p.Size, p.CFrame = size, cf
    p.Parent = model
    return p
end

function FittedRig.assemble(source, data, origin)
    assert(source:IsA("Model") or source:IsA("Folder"), "Select the imported Pieces model")
    assert(data.schema == 1, "Use the matching assembly module")
    origin = origin or CFrame.identity
    local found, pieces = {}, {}
    for _, p in source:GetDescendants() do
        if p:IsA("BasePart") then
            local key = string.match(p.Name, "^(V%d%d%d+)")
            assert(p:IsA("MeshPart") and key and data.pieces[key] and not found[key], "Unexpected or duplicate mesh "..p.Name)
            found[key] = p
        else
            assert(p:IsA("Model") or p:IsA("Folder") or p:IsA("SurfaceAppearance") or p:IsA("Attachment")
                or p:IsA("WrapLayer") or p:IsA("WrapTarget"), "Unexpected imported object "..p.ClassName)
        end
    end
    for key, info in data.pieces do
        local p = assert(found[key], "Missing mesh "..key)
        local size = Vector3.new(table.unpack(info.size))
        if p.MeshSize.Magnitude > 0 then
            local ratio = p.MeshSize / size
            local delta = ratio / math.max(ratio.X, ratio.Y, ratio.Z)
            assert(math.min(delta.X, delta.Y, delta.Z) > .97, "Reimport with original mesh axes and proportions for "..key)
        end
        assert(p.Archivable and data.links[info.joint], "Invalid mesh "..key)
    end
    local model = Instance.new("Model")
    model.Name = "Fitted"..data.rig
    local first = data.links.Torso or data.links.LowerTorso
    local body = {}
    local base = origin * CFrame.new(first.bind[1], first.bind[2], first.bind[3])
    local root = ghost(model, "HumanoidRootPart", Vector3.new(2,2,1), base)
    body.HumanoidRootPart = root
    for key, info in data.links do
        body[key] = ghost(model, key, Vector3.new(table.unpack(info.size)), origin*CFrame.new(table.unpack(info.center)))
    end
    for key, info in data.links do
        local a,b = body[info.parent],body[key]
        local joint = origin * CFrame.new(table.unpack(info.bind))
        local motor = Instance.new("Motor6D")
        motor.Name = info.motor
        motor.C0, motor.C1 = a.CFrame:ToObjectSpace(joint), b.CFrame:ToObjectSpace(joint)
        motor.Part0, motor.Part1 = a,b
        motor.Parent = a
    end
    for key, info in data.pieces do
        local p = found[key]:Clone()
        p.Name = key.." "..info.material
        p.Anchored, p.Massless = false, true
        p.CanCollide, p.CanTouch, p.CanQuery = false, false, false
        p.CastShadow = not info.ink
        p.Size = Vector3.new(table.unpack(info.size))
        p.PivotOffset = CFrame.identity
        p.CFrame = origin * CFrame.new(table.unpack(info.center))
        p.Color = Color3.fromRGB(table.unpack(info.color))
        p:SetAttribute("Segment",info.joint)
        p:SetAttribute("Ink",info.ink)
        p.Parent = body[info.joint]
        local weld = Instance.new("WeldConstraint")
        weld.Part0, weld.Part1 = body[info.joint],p
        weld.Parent = p
        pieces[key] = p
    end
    local ctrl = Instance.new("AnimationController")
    ctrl.Parent = model
    Instance.new("Animator",ctrl)
    model.PrimaryPart = root
    return model, pieces
end

return FittedRig
