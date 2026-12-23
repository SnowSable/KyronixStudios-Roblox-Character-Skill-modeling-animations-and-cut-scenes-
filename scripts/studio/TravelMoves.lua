-- TravelMoves (ModuleScript, client): root motion for root-relative R6 clips. While a clip plays, the
-- HumanoidRootPart follows the clip's root curve, so a move that travels (slash steps, jump attack, 180 turn,
-- death) ends where the body went instead of snapping back when the clip ends. Use it from a LocalScript on the
-- player's own character: the client owns that character's physics, so the CFrame changes replicate.

local TravelMoves = {}

-- Root curve: per frame at `fps`, the root's offset from where it was on frame 0, in frame 0's axes:
-- x studs (+ = right), z studs (+ = back; forward is -z), yaw degrees about +Y (+ = turn left).
export type Curve = { fps: number, x: { number }, z: { number }, yaw: { number } }
export type Opts = { fadeTime: number?, speed: number?, onEnd: ((reachedEnd: boolean) -> ())? }

local MARGIN = 0.2 -- the wall-check box is the R6 torso (2 x 2 x 1) shrunk by this much per side
local SKIN = 0.05 -- gap kept between the torso and a wall

local active = {} -- character -> finish() of the move driving it (one driver per character)
local loaded = setmetatable({}, { __mode = "k" }) -- Animator -> { [AnimationId] = AnimationTrack }

-- Curve value at clip time t (seconds): linear between frames, clamped to the first/last frame.
function TravelMoves.sample(curve: Curve, t: number): (number, number, number)
	local n = #curve.x
	local f = math.clamp(t * curve.fps, 0, n - 1) -- frame position, 0-based
	local i = math.min(math.floor(f), n - 2) + 1 -- 1-based index of the frame at or before t
	local a = f - (i - 1)
	local function at(v: { number }): number
		return v[i] + (v[i + 1] - v[i]) * a
	end
	return at(curve.x), at(curve.z), at(curve.yaw)
end

-- The math of play(), Roblox-free so selfcheck.lua can run it. Start: the clip is at time t0 and the root faces
-- world yaw facingYaw (radians). Returns stepTo(t) -> the world step (dx, dz studs, dyaw radians) from the
-- previous time to t. play() applies steps, not absolute targets: a step a wall blocked is dropped rather than
-- caught up in one lunge when the obstacle goes away, and knockback from elsewhere isn't fought.
function TravelMoves.stepper(curve: Curve, t0: number, facingYaw: number): (t: number) -> (number, number, number)
	local x0, z0, yaw0 = TravelMoves.sample(curve, t0)
	-- World yaw of the clip's frame 0, the frame the curve is written in. Forward: t0 = 0 and yaw(0) = 0.
	-- Reverse starts at the end (t0 = Length) with the body already turned by yaw(Length), so frame 0 is that much
	-- behind; after that, reverse is just t counting down to 0, and each step is the forward step negated.
	local originYaw = facingYaw - math.rad(yaw0)
	local c, s = math.cos(originYaw), math.sin(originYaw)
	return function(t: number)
		local x, z, yaw = TravelMoves.sample(curve, t)
		local dx, dz, dyaw = x - x0, z - z0, math.rad(yaw - yaw0)
		x0, z0, yaw0 = x, z, yaw
		-- Rotate by frame 0's yaw, never by the current facing, or a clip that turns while it steps would bend
		-- its path. Same as CFrame.Angles(0, originYaw, 0):VectorToWorldSpace(Vector3.new(dx, 0, dz)).
		return dx * c + dz * s, -dx * s + dz * c, dyaw
	end
end

-- Plays `animation` on the character's Animator and moves the root along `curve` while it plays.
-- Yields until the clip has loaded the first time (preload with ContentProvider:PreloadAsync to skip that).
function TravelMoves.play(character: Model, animation: Animation, curve: Curve, opts: Opts?): AnimationTrack
	local o: Opts = opts or {}
	local n = #curve.x
	assert(n >= 2 and #curve.z == n and #curve.yaw == n and (curve.fps or 0) > 0, "TravelMoves: bad curve")
	local speed = o.speed or 1
	local humanoid = character:FindFirstChildOfClass("Humanoid") :: Humanoid
	local hrp = character:FindFirstChild("HumanoidRootPart") :: BasePart
	local animator = humanoid:WaitForChild("Animator") :: Animator

	-- Load each clip once per Animator and replay it: an Animator stops playing new tracks past 256 loaded.
	local tracks = loaded[animator] or {}
	loaded[animator] = tracks
	local track = tracks[animation.AnimationId] or animator:LoadAnimation(animation)
	tracks[animation.AnimationId] = track
	track.Looped = false -- one-shots: a loop would wrap TimePosition to 0 and drag the root back to the start
	local waitStart = os.clock()
	while track.Length == 0 and os.clock() - waitStart < 5 do -- Length reads 0 until the asset has loaded
		task.wait()
	end
	if track.Length == 0 then
		warn("TravelMoves: " .. animation.AnimationId .. " did not load")
		return track
	end

	if active[character] then
		active[character]() -- a newer move takes over; the old one ends where it is
	end
	track:Play(o.fadeTime or 0.1, 1, speed)
	-- (Re)start at the beginning, or at the end when playing in reverse (negative speed counts down to 0).
	track.TimePosition = if speed < 0 then track.Length else 0

	-- AutoRotate turns the root toward the walk direction (or the camera in shift lock) every frame and would
	-- fight the curve's yaw. Walking is cancelled per frame with Move(zero) instead of zeroing WalkSpeed, so a
	-- sprint or stun script that changes WalkSpeed meanwhile isn't overwritten by a stale value on restore.
	local autoRotate = humanoid.AutoRotate
	humanoid.AutoRotate = false

	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { character }
	params.CollisionGroup = hrp.CollisionGroup -- stop only at what this character collides with,
	params.RespectCanCollide = true -- not at CanCollide-off parts (hitboxes, triggers)
	params.IgnoreWater = true -- and not at water
	-- Shapecasts ignore parts the box already overlaps, so a full-size torso box would miss a wall the character
	-- is touching. This box is MARGIN smaller per side, and MARGIN comes back off the hit distance.
	local box = Vector3.new(2, 2, 1) - Vector3.one * (2 * MARGIN)

	local look = hrp.CFrame.LookVector
	local stepTo = TravelMoves.stepper(curve, track.TimePosition, math.atan2(-look.X, -look.Z))
	local lastT, lastSpeed, lastClock = track.TimePosition, speed, os.clock()

	local function moveTo(t: number)
		local dx, dz, dyaw = stepTo(t)
		lastT = t
		-- x/z/yaw only: height stays with physics (gravity, slopes, steps, ledges), so the move follows the
		-- ground instead of a flat plane.
		local move = Vector3.new(dx, 0, dz)
		local dist = move.Magnitude
		if dist > 1e-4 then
			local hit = workspace:Blockcast(hrp.CFrame, box, move.Unit * (dist + MARGIN + SKIN), params)
			if hit then
				move = move.Unit * math.max(hit.Distance - MARGIN - SKIN, 0)
			end
		end
		hrp.CFrame = CFrame.Angles(0, dyaw, 0) * hrp.CFrame.Rotation + (hrp.Position + move)
	end

	local conn: RBXScriptConnection
	local function finish()
		conn:Disconnect()
		if active[character] == finish then
			active[character] = nil
		end
		-- Ended on its own, or early (Stop(), death, a newer move)? A track can't play faster than real time, so
		-- it reached its end only if the clip time left after our last sample fits in the time since (plus a
		-- frame of slack). Then take the curve to its end; otherwise leave the character where it is (no snap).
		local endT = if lastSpeed > 0 then track.Length else 0
		local reached = lastSpeed ~= 0
			and math.abs(endT - lastT) <= math.abs(lastSpeed) * (os.clock() - lastClock + 1 / 60)
		if reached and hrp:IsDescendantOf(workspace) then
			moveTo(endT)
		end
		humanoid.AutoRotate = autoRotate
		if o.onEnd then
			task.defer(o.onEnd, reached) -- deferred: an onEnd that starts the next move finds this one done
		end
	end

	local startedAlive = humanoid.Health > 0 -- a death clip starts dead and must still travel
	-- PreSimulation runs after this frame's animation step (TimePosition is current) and before physics, so
	-- gravity and collisions act on the moved root this same frame, and Move(zero) lands after the control
	-- script has set this frame's walk input.
	conn = game:GetService("RunService").PreSimulation:Connect(function()
		if not track.IsPlaying or (startedAlive and humanoid.Health <= 0) or not hrp:IsDescendantOf(workspace) then
			finish()
			return
		end
		humanoid:Move(Vector3.zero)
		moveTo(track.TimePosition)
		lastSpeed, lastClock = track.Speed, os.clock()
	end)
	active[character] = finish
	return track
end

return TravelMoves
