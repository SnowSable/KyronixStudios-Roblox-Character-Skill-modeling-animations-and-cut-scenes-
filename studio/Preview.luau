-- Builds temporary editable geometry for an offline Studio review.
-- The returned objects live in this session. Use the GLB and the kit for a saved asset.
local kit = script.Parent
local store = kit.Buffers
local encoding = game:GetService("EncodingService")
local assets = game:GetService("AssetService")
local function decoded(id)
    local group = assert(store:FindFirstChild(id), id)
    local chunks = {}
    for i = 1, #group:GetChildren() do
        chunks[i] = group[tostring(i)].Value
    end
    local src = encoding:Base64Decode(buffer.fromstring(table.concat(chunks)))
    return encoding:DecompressBuffer(src, Enum.CompressionAlgorithm.Zstd)
end
local function vec(buf, off)
    return Vector3.new(buffer.readf32(buf,off),buffer.readf32(buf,off+4),buffer.readf32(buf,off+8))
end
local function buildPart(key, info, images)
    local b = decoded(key)
    local n, f, tex = buffer.readu32(b,0), buffer.readu32(b,4), buffer.readu32(b,8)
    local off = 12
    assert(n<=60000 and f==info.triangles and f<=20000 and off+32*n+6*f==buffer.len(b),"Invalid geometry "..key)
    local em = assert(assets:CreateEditableMesh(),"Mesh budget "..key)
    local v, normals, uv = table.create(n), table.create(n), table.create(n)
    for i=1,n do
        v[i] = em:AddVertex(vec(b,off))
        normals[i] = em:AddNormal(vec(b,off+12))
        if tex>0 then uv[i] = em:AddUV(Vector2.new(buffer.readf32(b,off+24),buffer.readf32(b,off+28))) end
        off+=32
    end
    for _=1,f do
        local a,c,d = buffer.readu16(b,off)+1,buffer.readu16(b,off+2)+1,buffer.readu16(b,off+4)+1
        off+=6
        local face = em:AddTriangle(v[a],v[c],v[d])
        em:SetFaceNormals(face,{normals[a],normals[c],normals[d]})
        if tex>0 then em:SetFaceUVs(face,{uv[a],uv[c],uv[d]}) end
    end
    local p = assets:CreateMeshPartAsync(Content.fromObject(em), {CollisionFidelity=Enum.CollisionFidelity.Box,RenderFidelity=Enum.RenderFidelity.Precise})
    p.Name = key
    p.Anchored = true
    p.DoubleSided = info.twoSided
    p.Material = Enum.Material.SmoothPlastic
    if tex>0 then
        if not images[tex] then
            local b2 = decoded("T"..tex)
            local w,h = buffer.readu32(b2,0),buffer.readu32(b2,4)
            assert(w>0 and h>0 and w<=1024 and h<=1024 and buffer.len(b2)==8+w*h*4,"Invalid image")
            local bytes = buffer.create(w*h*4)
            buffer.copy(bytes,0,b2,8)
            local size = Vector2.new(w,h)
            local image = assert(assets:CreateEditableImage({Size=size}),"Image budget for "..key)
            image:WritePixelsBuffer(Vector2.zero,size,bytes)
            images[tex]=image
        end
        p.TextureContent=Content.fromObject(images[tex])
    end
    return p
end

return function(origin)
    local rig, data = require(kit.FittedRig),require(kit.Assembly)
    local raw=Instance.new("Model")
    local images={}
    local success, actor=pcall(function()
        for key,info in data.pieces do
            buildPart(key,info,images).Parent=raw
        end
        return rig.assemble(raw,data,origin or CFrame.identity)
    end)
    raw:Destroy()
    if not success then error(actor,2) end
    actor:SetAttribute("SessionPreview",true)
    return actor
end
