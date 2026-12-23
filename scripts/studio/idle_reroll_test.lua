-- Idle re-roll test (issue #23). Does the stock R6 Animate script switch between weighted idle variants, and only when
-- the playing clip reaches a keyframe named "End"? Does KeyframeReached fire for a KeyframeSequence registered with
-- KeyframeSequenceProvider (the toolkit's import route)? Is the switch a hard cut (0.0 s fade)?
-- Source being tested: the R6 Animate LocalScript (critic/idle_family.py quotes its lines).
--
-- Run with the Studio MCP execute_luau in the CLIENT datamodel of a play session in your test place
-- (a private test place) only; the player's character must be R6. It never publishes or saves anything. It edits only
-- this play session's character: Animate.idle children, plus Animate disabled and re-enabled to restart it. Stopping the
-- play session undoes everything.
-- Two phases, PHASE_S seconds each (keep the total under the execute_luau timeout):
--   "End"    : base + fidget, each 1 s, looped, last keyframe named "End"  -> expect switches (50/50 weights)
--   "NoEnd"  : the same clips with the default keyframe name               -> expect 0 switches, 0 "End" events
-- Returns a JSON report: per phase, the Core tracks seen, the switches (time, from, to, outgoing weight one Heartbeat
-- later), the KeyframeReached events by name (Roblox doesn't fire it for the default name "Keyframe", so the NoEnd phase
-- reports none) and the loops counted from TimePosition wrapping (proves the clips kept playing in the NoEnd phase).

local CONFIG = {
	PHASE_S = 12,        -- seconds per phase
	LENGTH = 1.0,        -- seconds per clip
	WEIGHTS = { 1, 1 },  -- base, fidget (Weight NumberValues under Animate.idle)
}

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")
local KSP = game:GetService("KeyframeSequenceProvider")

local char = Players.LocalPlayer.Character or Players.LocalPlayer.CharacterAdded:Wait()
local hum = char:WaitForChild("Humanoid")
assert(hum.RigType == Enum.HumanoidRigType.R6, "the player's character is not R6")
local animator = hum:WaitForChild("Animator")
local animate = char:WaitForChild("Animate")
local idleFolder = animate:WaitForChild("idle")

-- a 3-key looped clip: rest at 0 and LENGTH, the right arm raised (fidget) or the head turned (base) at the middle
local function makeSeq(name, endName, fidget)
	local seq = Instance.new("KeyframeSequence"); seq.Name = name; seq.Loop = true
	seq.Priority = Enum.AnimationPriority.Core
	for i, t in ipairs({ 0, CONFIG.LENGTH / 2, CONFIG.LENGTH }) do
		local kf = Instance.new("Keyframe"); kf.Time = t
		if i == 3 and endName then kf.Name = endName end
		local root = Instance.new("Pose"); root.Name = "HumanoidRootPart"; root.Weight = 0; root.Parent = kf
		local torso = Instance.new("Pose"); torso.Name = "Torso"; torso.Parent = root
		for _, part in ipairs({ "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg" }) do
			local p = Instance.new("Pose"); p.Name = part; p.Parent = torso
			if i == 2 and fidget and part == "Right Arm" then p.CFrame = CFrame.Angles(0, 0, math.rad(60)) end
			if i == 2 and not fidget and part == "Head" then p.CFrame = CFrame.Angles(0, math.rad(15), 0) end
		end
		kf.Parent = seq
	end
	return KSP:RegisterKeyframeSequence(seq) -- Studio temp id: use as-is
end

-- disabling Animate disconnects its handlers but leaves its tracks playing: stop them, then restart it so it re-reads
-- the idle folder and plays idle again
local function restartAnimate()
	animate.Disabled = true
	for _, tr in ipairs(animator:GetPlayingAnimationTracks()) do tr:Stop(0) end
	task.wait(0.1)
	animate.Disabled = false
end

local original = {}
for _, c in ipairs(idleFolder:GetChildren()) do table.insert(original, c) end

local function setIdle(baseId, fidgetId)
	for _, c in ipairs(idleFolder:GetChildren()) do c.Parent = nil end
	for i, id in ipairs({ baseId, fidgetId }) do
		local a = Instance.new("Animation"); a.Name = "Animation" .. i; a.AnimationId = id
		local w = Instance.new("NumberValue"); w.Name = "Weight"; w.Value = CONFIG.WEIGHTS[i]; w.Parent = a
		a.Parent = idleFolder
	end
	restartAnimate()
end

local function runPhase(label, baseId, fidgetId)
	setIdle(baseId, fidgetId)
	local ph = { phase = label, switches = {}, tracks = {}, reached = {}, loops = 0, base = baseId, fidget = fidgetId }
	local hooked, lastPos, current, t0 = {}, {}, nil, os.clock()
	local conn = RunService.Heartbeat:Connect(function()
		local now
		for _, tr in ipairs(animator:GetPlayingAnimationTracks()) do
			local id = tr.Animation and tr.Animation.AnimationId
			if (id == baseId or id == fidgetId) and tr.Priority == Enum.AnimationPriority.Core then
				if not hooked[tr] then
					hooked[tr] = true
					ph.tracks[#ph.tracks + 1] = { t = os.clock() - t0, clip = id == baseId and "base" or "fidget" }
					tr.KeyframeReached:Connect(function(n) ph.reached[n] = (ph.reached[n] or 0) + 1 end)
				end
				if tr.WeightTarget > 0 then now = tr end
				if lastPos[tr] and tr.TimePosition < lastPos[tr] - CONFIG.LENGTH / 2 then ph.loops += 1 end
				lastPos[tr] = tr.TimePosition
			end
		end
		if now and now ~= current then
			local prev = current; current = now
			if prev then
				local s = { t = os.clock() - t0, from = prev.Animation.AnimationId == baseId and "base" or "fidget",
					to = now.Animation.AnimationId == baseId and "base" or "fidget", prevTime = prev.TimePosition }
				task.spawn(function() -- one Heartbeat later; Animate has already Destroy()ed the old track, so read it in a pcall
					RunService.Heartbeat:Wait()
					pcall(function() s.outgoingWeightNextFrame = prev.WeightCurrent end)
				end)
				ph.switches[#ph.switches + 1] = s
			end
		end
	end)
	task.wait(CONFIG.PHASE_S)
	conn:Disconnect()
	return ph
end

local report = {}
local ok, err = pcall(function()
	report[1] = runPhase("End", makeSeq("IdleBase_End", "End", false), makeSeq("IdleFidget_End", "End", true))
	report[2] = runPhase("NoEnd", makeSeq("IdleBase_NoEnd", nil, false), makeSeq("IdleFidget_NoEnd", nil, true))
end)
-- restore the original idle animations (the play session is thrown away on stop anyway)
for _, c in ipairs(idleFolder:GetChildren()) do c.Parent = nil end
for _, c in ipairs(original) do c.Parent = idleFolder end
restartAnimate()
if not ok then return "ERROR " .. tostring(err) .. " " .. HttpService:JSONEncode(report) end

local lines = { HttpService:JSONEncode(report) }
for _, ph in ipairs(report) do
	lines[#lines + 1] = string.format("%s: %d switches, %d tracks, %d loops, End reached %d", ph.phase,
		#ph.switches, #ph.tracks, ph.loops, ph.reached.End or 0)
end
return table.concat(lines, "\n")
