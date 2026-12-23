-- Import clip JSON (studio/rbxanim_to_json.py) served by blender/serve.py into ReplicatedStorage.R6Anims as KeyframeSequences.
-- Set URL, run via execute_luau. HRP pose weight 0 -> Torso -> limbs, Linear easing (the bake is per-frame).
local URL = "http://127.0.0.1:8766/clips.json"
local HS = game:GetService("HttpService")
local data = HS:JSONDecode(HS:GetAsync(URL))
local R6Anims = game.ReplicatedStorage:FindFirstChild("R6Anims") or Instance.new("Folder", game.ReplicatedStorage)
R6Anims.Name = "R6Anims"
local P = {"Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg"}
local out = {}
for name, clip in pairs(data) do
	local old = R6Anims:FindFirstChild(name); if old then old:Destroy() end
	local seq = Instance.new("KeyframeSequence"); seq.Name = name; seq.Loop = clip.loop
	seq.Priority = Enum.AnimationPriority[clip.priority]
	for ki, k in ipairs(clip.keys) do
		local kf = Instance.new("Keyframe"); kf.Time = k[1]
		if clip["end"] and ki == #clip.keys then kf.Name = "End" end -- stock Animate re-rolls only at a keyframe named "End" (issue #23)
		local function cf(i) local v = k[i + 1]; return CFrame.new(v[1], v[2], v[3], v[4], v[5], v[6], v[7]) end
		local root = Instance.new("Pose"); root.Name = "HumanoidRootPart"; root.Weight = 0; root.Parent = kf
		local torso = Instance.new("Pose"); torso.Name = "Torso"; torso.CFrame = cf(1); torso.EasingStyle = Enum.PoseEasingStyle.Linear; torso.Parent = root
		for i = 2, 6 do local p = Instance.new("Pose"); p.Name = P[i]; p.CFrame = cf(i); p.EasingStyle = Enum.PoseEasingStyle.Linear; p.Parent = torso end
		kf.Parent = seq
	end
	seq.Parent = R6Anims
	table.insert(out, name .. " " .. #seq:GetKeyframes())
end
return table.concat(out, ", ")
