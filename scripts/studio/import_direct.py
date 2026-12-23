"""Clip JSON (gen/rbx_export.clip_json) -> one self-contained Luau snippet per clip for Studio's execute_luau: no HttpService,
no local server. Frames are packed as int16 (positions x1000, quaternions x32767), base64 in the code, decoded with buffer.
Builds ReplicatedStorage.R6Anims.<name> (KeyframeSequence, every frame a Linear keyframe, HRP pose weight 0 -> Torso ->
limbs; optional constant Handle pose under Right Arm; KeyframeMarkers from the clip's markers).

    python studio/import_direct.py clips.json outdir [--handle 'r00,r01,...,r22'] [--suffix _v1]
"""
import base64, json, os, struct, sys

LUA = r'''local name, loop, pri, n, B64, MARK, HANDLE = %(name)s, %(loop)s, %(pri)s, %(n)d, %(b64)s, %(marks)s, %(handle)s
local A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local L = {}; for i = 1, 64 do L[string.byte(A, i)] = i - 1 end
local out, bits, nb = table.create(#B64 * 3 // 4), 0, 0
for i = 1, #B64 do
	local v = L[string.byte(B64, i)]
	if v then bits = bit32.bor(bit32.lshift(bits, 6), v); nb += 6
		if nb >= 8 then nb -= 8; table.insert(out, string.char(bit32.band(bit32.rshift(bits, nb), 255))) end end
end
local buf = buffer.fromstring(table.concat(out))
assert(buffer.len(buf) == n * 6 * 7 * 2, "size " .. buffer.len(buf))
local P = {"Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg"}
local folder = game.ReplicatedStorage:FindFirstChild("R6Anims") or Instance.new("Folder", game.ReplicatedStorage)
folder.Name = "R6Anims"
local old = folder:FindFirstChild(name); if old then old:Destroy() end
local seq = Instance.new("KeyframeSequence"); seq.Name = name; seq.Loop = loop; seq.Priority = Enum.AnimationPriority[pri]
local o = 0
local function rd() local v = buffer.readi16(buf, o); o += 2; return v end
for f = 0, n - 1 do
	local kf = Instance.new("Keyframe"); kf.Time = f / 60
	local root = Instance.new("Pose"); root.Name = "HumanoidRootPart"; root.Weight = 0; root.Parent = kf
	local poses = {}
	for i = 1, 6 do
		local x, y, z = rd() / 1000, rd() / 1000, rd() / 1000
		local qx, qy, qz, qw = rd() / 32767, rd() / 32767, rd() / 32767, rd() / 32767
		local p = Instance.new("Pose"); p.Name = P[i]; p.EasingStyle = Enum.PoseEasingStyle.Linear
		p.CFrame = CFrame.new(x, y, z, qx, qy, qz, qw)
		p.Parent = (i == 1) and root or poses[1]
		poses[i] = p
	end
	if HANDLE then
		local h = Instance.new("Pose"); h.Name = "Handle"; h.EasingStyle = Enum.PoseEasingStyle.Linear
		h.CFrame = CFrame.new(0, 0, 0, table.unpack(HANDLE)); h.Parent = poses[3]
	end
	for mk, mf in pairs(MARK) do
		if mf == f then local m = Instance.new("KeyframeMarker"); m.Name = mk; kf:AddMarker(m) end
	end
	kf.Parent = seq
end
seq.Parent = folder
return name .. ": " .. #seq:GetKeyframes() .. " keyframes, " .. string.format("%%.2f", (n - 1) / 60) .. " s"
'''


def lua(name, clip, handle=None):
    raw = bytearray()
    for row in clip['keys']:
        for v in row[1:]:
            x, y, z, qx, qy, qz, qw = v
            raw += struct.pack('<7h', *[round(a * 1000) for a in (x, y, z)], *[round(a * 32767) for a in (qx, qy, qz, qw)])
    marks = '{' + ', '.join(f'["{k}"] = {round(t * 60)}' for k, t in clip.get('markers', {}).items()) + '}'
    h = '{' + ', '.join(f'{x:.6f}' for x in handle) + '}' if handle else 'nil'
    return LUA % dict(name=json.dumps(name), loop='true' if clip['loop'] else 'false', pri=json.dumps(clip['priority']), n=len(clip['keys']),
                      b64='"' + base64.b64encode(bytes(raw)).decode() + '"', marks=marks, handle=h)


if __name__ == '__main__':
    a = sys.argv[1:]; data = json.load(open(a[0])); outdir = a[1]; os.makedirs(outdir, exist_ok=True)
    handle = [float(x) for x in a[a.index('--handle') + 1].split(',')] if '--handle' in a else None
    suf = a[a.index('--suffix') + 1] if '--suffix' in a else ''
    for nm, clip in data.items():
        code = lua(nm + suf, clip, handle)
        open(os.path.join(outdir, f'import_{nm}{suf}.lua'), 'w').write(code)
        print(nm + suf, len(code), 'chars')
