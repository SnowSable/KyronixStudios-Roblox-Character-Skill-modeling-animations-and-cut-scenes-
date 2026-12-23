-- R6 stock play test (issue #12: Adaptive Animation full release, 29 Apr 2026, and R6 imports).
-- Plays KeyframeSequences from ReplicatedStorage.R6Anims (studio/import_clip.lua or studio/clip_to_luau.py put them
-- there) on a STOCK R6 rig through its Animator, samples every Motor6D.Transform and compares it with the clip's own
-- poses (linear between keys: the bakes are per-frame Linear). Reports, per clip and Workspace.Retargeting mode:
--   * max position / rotation error per joint (pass: <= POS_TOL studs and ROT_TOL degrees),
--   * whether each joint MOVES as much as the clip says (the DevForum bug: Torso still, limbs stiff),
--   * the track's weight and length as Studio sees them.
-- Run it with the Studio MCP execute_luau, in a private test place only. It never
-- publishes and never saves anything; Workspace.Retargeting is restored to its original value at the end.
--   Edit datamodel  : CONTEXT "edit"   - Animator:StepAnimations sampling at exact times (deterministic).
--   Server datamodel: CONTEXT "server" - a stock R6 NPC in a play session, real-time Play, Heartbeat sampling.
--   Client datamodel: CONTEXT "client" - the player's own character (must be R6), real-time Play, Heartbeat sampling.
-- Returns a JSON report (HttpService:JSONEncode) followed by one summary line per clip and mode.
-- Live contexts cost ~(clip length + up to 5 s of waits) per clip and mode: keep CLIPS to a few per call so the
-- execute_luau call doesn't time out (a cut-off run leaves Retargeting changed; the next run cleans up its rigs).

local CONFIG = {
	CONTEXT = "edit",          -- "edit" | "server" | "client" (must match the datamodel the code runs in)
	CLIPS = nil,               -- nil = every KeyframeSequence in ReplicatedStorage.R6Anims, or {"M1_Jab_v8", ...}
	MODES = { "Default", "Disabled", "Enabled" }, -- Enum.AnimatorRetargetingMode names to test (skipped if absent)
	FPS = 60,                  -- edit-mode sample rate
	POS_TOL = 0.001,           -- studs
	ROT_TOL = 1.0,             -- degrees
	RT_POS_TOL = 0.01,         -- runtime tolerances (Heartbeat sampling can sit a frame off the track time)
	RT_ROT_TOL = 2.0,
	STIFF_RATIO = 0.5,         -- a joint is STIFF if it moves < this share of what the clip asks for (a label: any
	                           -- stiff joint already fails the error tolerance; it names which joint and how stiff)
	STIFF_MIN_DEG = 5,         -- ... and the clip asks for at least this much rotation (or 0.1 studs)
}

local RS = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local HS = game:GetService("HttpService")
local KSP = game:GetService("KeyframeSequenceProvider")

local JOINTS = { "Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg" } -- named by Part1 = Pose name

local function deg(a, b) -- rotation angle between two CFrames, degrees
	local _, ang = (a.Rotation:Inverse() * b.Rotation):ToAxisAngle()
	ang = math.abs(math.deg(ang)) % 360
	return ang > 180 and 360 - ang or ang
end

-- the clip's poses: {times = {...}, poses = {joint = {CFrame per key or nil}}, nonlinear = n}
local function readClip(seq)
	local kfs = seq:GetKeyframes()
	table.sort(kfs, function(a, b) return a.Time < b.Time end)
	local c = { times = {}, poses = {}, nonlinear = 0, name = seq.Name, loop = seq.Loop }
	for _, j in ipairs(JOINTS) do c.poses[j] = {} end
	for i, kf in ipairs(kfs) do
		c.times[i] = kf.Time
		for _, p in ipairs(kf:GetDescendants()) do
			if p:IsA("Pose") and c.poses[p.Name] and p.Weight > 0 then
				c.poses[p.Name][i] = p.CFrame
				if p.EasingStyle ~= Enum.PoseEasingStyle.Linear and i < #kfs then c.nonlinear += 1 end
			end
		end
	end
	return c
end

-- expected Transform of a joint at time t (linear between the keys that carry that joint; identity if none)
local function expected(c, j, t)
	local ts, ps = c.times, c.poses[j]
	local prevI, nextI
	for i = 1, #ts do
		if ps[i] then
			if ts[i] <= t then prevI = i elseif not nextI then nextI = i end
		end
	end
	if not prevI and not nextI then return CFrame.identity end
	if not prevI then return ps[nextI] end
	if not nextI then return ps[prevI] end
	local a = (t - ts[prevI]) / (ts[nextI] - ts[prevI])
	return ps[prevI]:Lerp(ps[nextI], a)
end

-- how far a joint travels over the clip (from its first pose): max rotation (deg) and max translation (studs)
local function travel(list, first)
	local r, p = 0, 0
	for _, cf in ipairs(list) do
		r = math.max(r, deg(first, cf)); p = math.max(p, (cf.Position - first.Position).Magnitude)
	end
	return r, p
end

local function motorsOf(model)
	local m = {}
	for _, d in ipairs(model:GetDescendants()) do
		if d:IsA("Motor6D") and d.Part1 then m[d.Part1.Name] = d end
	end
	return m
end

local function stockR6(name)
	local m = Players:CreateHumanoidModelFromDescription(Instance.new("HumanoidDescription"), Enum.HumanoidRigType.R6)
	m.Name = name
	m.Parent = workspace
	m:PivotTo(CFrame.new(0, 60, 400)) -- out of the way of the place's content
	m.HumanoidRootPart.Anchored = true
	return m
end

local function animatorOf(model)
	local hum = model:FindFirstChildOfClass("Humanoid")
	return hum:FindFirstChildOfClass("Animator") or Instance.new("Animator", hum), hum
end

local OURS = {} -- every track this run loads, so a failed run can still stop them

local function loadTrack(animator, seq)
	local a = Instance.new("Animation")
	a.AnimationId = KSP:RegisterKeyframeSequence(seq) -- Studio temp id: use as-is, no rbxassetid:// prefix
	local tr = animator:LoadAnimation(a)
	table.insert(OURS, tr)
	local t0 = os.clock()
	while tr.Length == 0 and os.clock() - t0 < 3 do task.wait(0.05) end -- ~0.2 s async load
	return tr
end

-- samples: list of {t, {joint = CFrame}}; returns the per-clip result row
local function score(c, samples, posTol, rotTol)
	local row = { joints = {}, samples = #samples, pass = true, stiff = {} }
	for _, j in ipairs(JOINTS) do
		local pe, re, worstT = 0, 0, 0
		local got, want = {}, {}
		for _, s in ipairs(samples) do
			local e, a = expected(c, j, s[1]), s[2][j]
			if a then
				local dp, dr = (a.Position - e.Position).Magnitude, deg(e, a)
				if dp > pe or dr > re then worstT = s[1] end
				pe, re = math.max(pe, dp), math.max(re, dr)
				table.insert(got, a); table.insert(want, e)
			end
		end
		local wr, wp = 0, 0
		local gr, gp = 0, 0
		if #want > 0 then
			wr, wp = travel(want, want[1]); gr, gp = travel(got, got[1])
		end
		local stiff = (wr >= CONFIG.STIFF_MIN_DEG and gr < CONFIG.STIFF_RATIO * wr)
			or (wp >= 0.1 and gp < CONFIG.STIFF_RATIO * wp)
		row.joints[j] = {
			pos_err = math.round(pe * 1e5) / 1e5, rot_err = math.round(re * 1e3) / 1e3, worst_t = math.round(worstT * 1e3) / 1e3,
			want_rot = math.round(wr * 10) / 10, got_rot = math.round(gr * 10) / 10,
			want_pos = math.round(wp * 1e3) / 1e3, got_pos = math.round(gp * 1e3) / 1e3, missing = #got == 0,
		}
		if stiff then table.insert(row.stiff, j) end
		if #got == 0 or pe > posTol or re > rotTol or stiff then row.pass = false end
	end
	return row
end

local function grab(motors)
	local s = {}
	for _, j in ipairs(JOINTS) do if motors[j] then s[j] = motors[j].Transform end end
	return s
end

-- edit mode: exact times through Animator:StepAnimations (works outside Play; plugin/command-bar security)
local function runEdit(c, seq)
	local model = stockR6("_R6Playtest")
	local animator = animatorOf(model)
	local motors = motorsOf(model)
	local tr = loadTrack(animator, seq)
	local info = { length = tr.Length }
	tr:Play(0, 1, 0) -- fade 0, weight 1, speed 0: we set TimePosition ourselves
	animator:StepAnimations(0)
	info.weight = tr.WeightCurrent
	local samples = {}
	local n = math.floor(tr.Length * CONFIG.FPS + 1e-6)
	for f = 0, n do
		local t = math.min(f / CONFIG.FPS, tr.Length - 1e-4) -- TimePosition = Length wraps to 0
		tr.TimePosition = t
		animator:StepAnimations(0)
		table.insert(samples, { tr.TimePosition, grab(motors) })
	end
	tr:Stop(0)
	model:Destroy()
	return samples, info
end

-- Enum.AnimationPriority.Core has Value 1000 but is the LOWEST priority (the default Animate tracks use it)
local function rank(p) return p == Enum.AnimationPriority.Core and -1 or p.Value end

-- play session: real-time playback, one pass, sampled every Heartbeat
local function runLive(c, seq, model, ownModel)
	local animator, hum = animatorOf(model)
	local motors = motorsOf(model)
	local tr = loadTrack(animator, seq)
	local info = { length = tr.Length, rig = hum.RigType.Name }
	-- On a character that persists between clips (CONTEXT "client"), the previous clip's track can still be fading
	-- out at the same priority (measured 2026-10-09: an Action track at weight 0.22 blended into the next clip's
	-- first frames, 17-23 deg off). Wait until no other track at this priority or above is playing (max 2 s).
	local t1 = os.clock()
	repeat
		local busy = false
		for _, o in ipairs(animator:GetPlayingAnimationTracks()) do
			if o ~= tr and rank(o.Priority) >= rank(tr.Priority) and o.WeightCurrent > 1e-3 then busy = true end
		end
		if busy then task.wait(0.05) end
	until not busy or os.clock() - t1 > 2
	local others = {}
	for _, o in ipairs(animator:GetPlayingAnimationTracks()) do
		if o ~= tr then table.insert(others, (o.Animation and o.Animation.Name or "?") .. "/" .. o.Priority.Name) end
	end
	info.others = table.concat(others, " ") -- e.g. the Animate script's idle at Core: lower priority, overridden
	local samples, last, conn = {}, -1, nil
	local done = false
	tr:Play(0, 1, 1)
	local t0 = os.clock()
	conn = RunService.Heartbeat:Connect(function()
		local tp = tr.TimePosition
		if tp + 1e-4 < last or not tr.IsPlaying or os.clock() - t0 > tr.Length + 1 then done = true; return end
		last = tp
		local w = tr.WeightCurrent
		info.max_weight = math.max(info.max_weight or 0, w) -- over every frame, so a track that never fades in shows it
		if w < 0.999 then -- the first Heartbeat after Play() comes before the Animator's first step: Transform is
			info.skipped = (info.skipped or 0) + 1 -- still the rest pose and the weight 0 (measured 2026-10-09)
			return
		end
		info.weight = math.min(info.weight or 1, w)
		table.insert(samples, { tp, grab(motors) })
	end)
	while not done do task.wait() end
	conn:Disconnect()
	tr:Stop(0)
	tr:Destroy()
	if ownModel then model:Destroy() end
	return samples, info
end

-- main ----------------------------------------------------------------------------------------------------------
local function cleanup() -- stock rigs and tracks left by this run, or by an earlier run that was cut off
	for _, tr in ipairs(OURS) do pcall(function() tr:Stop(0); tr:Destroy() end) end
	for _, m in ipairs(workspace:GetChildren()) do
		if m.Name == "_R6Playtest" and m:IsA("Model") then m:Destroy() end
	end
end
cleanup()
local folder = RS:FindFirstChild("R6Anims")
assert(folder, "ReplicatedStorage.R6Anims is missing: import the clips first (studio/clip_to_luau.py or import_clip.lua)")
local seqs = {}
if CONFIG.CLIPS then
	for _, n in ipairs(CONFIG.CLIPS) do
		local s = folder:FindFirstChild(n); assert(s and s:IsA("KeyframeSequence"), "no KeyframeSequence " .. n)
		table.insert(seqs, s)
	end
else
	for _, s in ipairs(folder:GetChildren()) do if s:IsA("KeyframeSequence") then table.insert(seqs, s) end end
	table.sort(seqs, function(a, b) return a.Name < b.Name end)
end

local okR, originalMode = pcall(function() return workspace.Retargeting end)
local report = { context = CONFIG.CONTEXT, studio = version(), original_retargeting = okR and originalMode.Name or "n/a", runs = {} }
local lines = {}
local modes = okR and CONFIG.MODES or { "n/a" }

local playerModel
if CONFIG.CONTEXT == "client" then
	local lp = Players.LocalPlayer
	playerModel = lp.Character or lp.CharacterAdded:Wait()
	local hum = playerModel:WaitForChild("Humanoid")
	report.player_rig = hum.RigType.Name
	assert(hum.RigType == Enum.HumanoidRigType.R6, "the player's character is " .. hum.RigType.Name .. ", not R6 (Game Settings -> Avatar)")
end

local okRun, err = pcall(function()
	for _, mode in ipairs(modes) do
		if mode ~= "n/a" then
			local okSet = pcall(function() workspace.Retargeting = Enum.AnimatorRetargetingMode[mode] end)
			if not okSet then table.insert(lines, "skip mode " .. mode .. " (can't set it here)"); continue end
			local actual = workspace.Retargeting.Name -- the write can be accepted and ignored: check it took
			if actual ~= mode then table.insert(lines, "skip mode " .. mode .. " (set, but reads back " .. actual .. ")"); continue end
		end
		for _, seq in ipairs(seqs) do
			local c = readClip(seq)
			local samples, info
			if CONFIG.CONTEXT == "edit" then
				samples, info = runEdit(c, seq)
			elseif CONFIG.CONTEXT == "server" then
				samples, info = runLive(c, seq, stockR6("_R6Playtest"), true)
			else
				samples, info = runLive(c, seq, playerModel, false)
			end
			local live = CONFIG.CONTEXT ~= "edit"
			local row = score(c, samples, live and CONFIG.RT_POS_TOL or CONFIG.POS_TOL, live and CONFIG.RT_ROT_TOL or CONFIG.ROT_TOL)
			row.clip, row.mode, row.length, row.weight, row.rig = seq.Name, mode, info.length, info.weight, info.rig
			row.keys, row.nonlinear_keys, row.loop, row.skipped, row.others = #c.times, c.nonlinear, c.loop, info.skipped or 0, info.others
			row.max_weight, row.retargeting_actual = info.max_weight or info.weight, okR and workspace.Retargeting.Name or "n/a"
			table.insert(report.runs, row)
			local worstP, worstR = 0, 0
			for _, j in ipairs(JOINTS) do
				worstP = math.max(worstP, row.joints[j].pos_err); worstR = math.max(worstR, row.joints[j].rot_err)
			end
			if row.samples < 2 then row.pass = false end
			table.insert(lines, string.format("%s %-22s %-8s %s  n=%d (skipped %d) len=%.3f w=%.2f  max %.5f st / %.3f deg  stiff: %s  others: %s",
				row.pass and "PASS" or "FAIL", seq.Name, mode, CONFIG.CONTEXT, row.samples, row.skipped, info.length or -1, info.weight or -1,
				worstP, worstR, #row.stiff > 0 and table.concat(row.stiff, ",") or "none", info.others or ""))
		end
	end
end)
if okR then pcall(function() workspace.Retargeting = originalMode end) end -- always restore
cleanup()
if not okRun then table.insert(lines, "ERROR " .. tostring(err)) end
if #report.runs == 0 then table.insert(lines, "FAIL no runs (no clips in R6Anims, or every mode was skipped)") end
return HS:JSONEncode(report) .. "\n" .. table.concat(lines, "\n")
