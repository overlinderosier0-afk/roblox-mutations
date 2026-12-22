--!strict
-- Mutations Araignee, Laser et Lianes : LocalScript a placer dans StarterPlayer > StarterPlayerScripts.
-- Chaque modele importe va dans ReplicatedStorage et porte le nom du tag :
--     Araignee_Mutation.fbx -> "AraigneeMutation", Laser_Mutation.fbx -> "LaserMutation", Lianes_Mutation.fbx -> "LianesMutation"
-- Cote serveur, pour declencher une mutation :
--     character:SetAttribute("MutationStart", workspace:GetServerTimeNow())
--     character:AddTag("AraigneeMutation")
-- Laser et Lianes visent la souris (ou le doigt) tant que le bouton est maintenu. Pour un PNJ, le serveur
-- met l'attribut "MutationTarget" (Vector3) sur le personnage.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

type Piece = { size: Vector3, offset: Vector3 }
type Foot = { pos: Vector3, from: Vector3, stepStart: number? }
type Stamp = { name: string, key: string, cf: CFrame, born: number, life: number, scale: number }
type Body = { root: BasePart, torso: BasePart, head: BasePart }
type State = {
	tag: string,
	template: Instance,
	character: Model,
	start: number,
	visuals: Model,
	parts: { [string]: MeshPart },
	joints: { [string]: Motor6D | AnimationConstraint },
	hidden: { [BasePart]: number },
	feet: { Foot },
	stamps: { Stamp },
	stampCount: number,
	reach: number,
	reachTarget: Vector3,
	aim: Vector3?,
	lastSent: number,
	rope: { Instance },
	ray: RaycastParams,
}

-- DATA BEGIN (genere par source/mutations_build.py, ne pas modifier a la main)
local THIGH, SHIN = 3.6, 4.3
local PIECES: { [string]: Piece } = {
	Cuisse = { size = Vector3.new(1.2136, 1.2205, 4.0500), offset = Vector3.new(-0.0072, -0.0003, -1.9250) },
	Tibia = { size = Vector3.new(1.0000, 1.0000, 4.0600), offset = Vector3.new(0.0082, -0.0104, -1.5300) },
	CuisseChair = { size = Vector3.new(2.1142, 1.1980, 4.2583), offset = Vector3.new(-0.4429, 0.0054, -1.6931) },
	TibiaChair = { size = Vector3.new(1.2629, 1.0455, 1.5500), offset = Vector3.new(-0.1186, -0.0069, -3.5250) },
	Rayon = { size = Vector3.new(0.1400, 0.1400, 1.0000), offset = Vector3.new(-0.0000, 0.0000, -0.5000) },
	RayonHalo = { size = Vector3.new(0.4555, 0.4503, 1.0000), offset = Vector3.new(0.0036, 0.0055, -0.5000) },
	Eclats = { size = Vector3.new(2.9989, 1.8706, 1.5701), offset = Vector3.new(0.0886, 0.5290, 0.1018) },
	Yeux = { size = Vector3.new(1.0974, 0.6803, 0.6443), offset = Vector3.new(-0.0601, 0.0595, -0.3380) },
	Impact = { size = Vector3.new(1.9847, 2.2096, 2.1508), offset = Vector3.new(0.2165, 0.1694, 0.0500) },
	Brulure = { size = Vector3.new(2.0359, 0.1522, 1.9610), offset = Vector3.new(0.0494, 0.0161, 0.0550) },
	Bras = { size = Vector3.new(1.2155, 1.2278, 1.0000), offset = Vector3.new(-0.0024, -0.0012, -0.5000) },
	Main = { size = Vector3.new(1.7141, 1.6240, 1.3000), offset = Vector3.new(-0.0000, 0.0000, -0.5500) },
	Sol = { size = Vector3.new(1.9133, 0.4918, 2.7855), offset = Vector3.new(-0.0638, 0.2259, 0.0261) },
	Bourgeon = { size = Vector3.new(0.3153, 0.3400, 0.3315), offset = Vector3.new(-0.0000, 0.0000, 0.0000) },
	FleursTorse = { size = Vector3.new(2.5503, 2.1147, 1.6458), offset = Vector3.new(-0.0093, 0.0140, -0.0050) },
	FleursMembre = { size = Vector3.new(1.3695, 1.0848, 1.5410), offset = Vector3.new(0.0248, 0.0091, 0.0033) },
}
-- DATA END

local PIECES_BY_TAG: { [string]: { string } } = {
	AraigneeMutation = { "Cuisse", "Tibia", "CuisseChair", "TibiaChair" },
	LaserMutation = { "Rayon", "RayonHalo", "Eclats", "Yeux", "Impact", "Brulure" },
	LianesMutation = { "Bras", "Main", "Sol", "Bourgeon", "FleursTorse", "FleursMembre" },
}
local NEON: { [string]: { color: Color3, transparency: number } } = {
	Rayon = { color = Color3.fromRGB(255, 225, 220), transparency = 0 },
	RayonHalo = { color = Color3.fromRGB(255, 20, 30), transparency = 0.35 },
	Eclats = { color = Color3.fromRGB(255, 25, 25), transparency = 0.1 },
	Yeux = { color = Color3.fromRGB(255, 90, 80), transparency = 0 },
	Impact = { color = Color3.fromRGB(255, 120, 40), transparency = 0.15 },
	Bourgeon = { color = Color3.fromRGB(40, 255, 120), transparency = 0 },
}

local RANGE = 200 -- portee du laser et des lianes (studs)
local READY = 4.8 -- le laser et les lianes sont utilisables apres la transformation
local STEP_TIME, STEP_DISTANCE = 0.16, 1.8
local MAX_STAMPS = 40

type Leg = { side: string, kinds: { string }, hip: Vector3, home: Vector3, start: number, grow: number }
-- hip : fraction de la taille du torse. home : pied au repos, en studs autour du personnage.
local LEGS: { Leg } = {
	{ side = "Right", kinds = { "Arm", "Hand" }, hip = Vector3.new(0.4, 0.3, -0.2), home = Vector3.new(4.4, 0, -3.2), start = 0.8, grow = 1.1 },
	{ side = "Left", kinds = { "Arm", "Hand" }, hip = Vector3.new(-0.4, 0.3, -0.2), home = Vector3.new(-4.4, 0, -3.2), start = 3.2, grow = 0.5 },
	{ side = "Right", kinds = { "Leg", "Foot" }, hip = Vector3.new(0.4, -0.3, 0.2), home = Vector3.new(4.4, 0, 3.2), start = 3.5, grow = 0.5 },
	{ side = "Left", kinds = { "Leg", "Foot" }, hip = Vector3.new(-0.4, -0.3, 0.2), home = Vector3.new(-4.4, 0, 3.2), start = 3.8, grow = 0.5 },
}

local player = Players.LocalPlayer
local random = Random.new()
local states: { State } = {}
local pointer: Vector3? = nil -- position a l'ecran tant que le joueur vise
local pointerInput: InputObject? = nil

local function ramp(t: number, from: number, to: number): number
	return math.clamp((t - from) / (to - from), 0, 1)
end

local function ease(t: number, from: number, to: number): number
	return TweenService:GetValue(ramp(t, from, to), Enum.EasingStyle.Back, Enum.EasingDirection.Out)
end

-- ---------- pieces ----------

-- Les tailles viennent des donnees Blender : l'echelle choisie a l'import n'a donc pas d'effet.
local function show(state: State, name: string, key: string, cf: CFrame, scale: Vector3): MeshPart
	local piece, neon = PIECES[name], NEON[name]
	local part = state.parts[key]
	if not part then
		-- lihfolk-ignore: findfirstchild-chain (attach verifie que chaque piece existe)
		part = (state.template:FindFirstChild(name, true) :: MeshPart):Clone()
		part.Anchored = true
		part.CanCollide = false
		part.CanTouch = false
		part.CanQuery = false
		if neon then
			part.Material = Enum.Material.Neon
			part.Color = neon.color
			part.CastShadow = false
		end
		part.Parent = state.visuals
		state.parts[key] = part
	end
	part.Transparency = if math.min(scale.X, scale.Y, scale.Z) < 0.02 then 1 elseif neon then neon.transparency else 0
	part.Size = piece.size * scale
	part.CFrame = cf * CFrame.new(piece.offset * scale)
	return part
end

local function glow(part: BasePart, color: Color3, range: number, brightness: number)
	local light = part:FindFirstChildOfClass("PointLight")
	if not light then
		light = Instance.new("PointLight")
		light.Parent = part
	end
	light.Color, light.Range, light.Brightness = color, range, brightness
end

-- Traces au sol (brulures, touffes) : grandissent, durent, puis disparaissent.
local function stamp(state: State, name: string, position: Vector3, normal: Vector3, born: number, life: number, scale: number)
	state.stampCount += 1
	table.insert(state.stamps, {
		name = name,
		key = `{name}{state.stampCount}`,
		cf = CFrame.lookAt(position, position + normal) * CFrame.Angles(-math.pi / 2, 0, 0)
			* CFrame.Angles(0, random:NextNumber(0, 2 * math.pi), 0),
		born = born,
		life = life,
		scale = scale,
	})
end

local function updateStamps(state: State, now: number)
	for i = #state.stamps, 1, -1 do
		local s = state.stamps[i]
		local age = now - s.born
		if age > s.life or #state.stamps - i >= MAX_STAMPS then
			local part = state.parts[s.key]
			if part then
				part:Destroy()
				state.parts[s.key] = nil
			end
			table.remove(state.stamps, i)
		else
			show(state, s.name, s.key, s.cf, Vector3.one * s.scale * math.min(ramp(age, 0, 0.3), ramp(s.life - age, 0, 1)))
		end
	end
end

-- ---------- corps du personnage ----------

local function limbParts(character: Model, side: string, kinds: { string }): { BasePart }
	local found = {}
	for _, child in character:GetChildren() do
		if child:IsA("BasePart") and child.Name:find(side, 1, true) == 1 then
			for _, kind in kinds do
				if child.Name:find(kind, 1, true) then
					table.insert(found, child)
					break
				end
			end
		end
	end
	return found
end

local function hideLimb(state: State, side: string, kinds: { string })
	for _, part in limbParts(state.character, side, kinds) do
		if state.hidden[part] == nil then
			state.hidden[part] = part.Transparency
			part.Transparency = 1
		end
	end
end

-- Ajoute une rotation autour d'une articulation, par-dessus l'animation en cours (R6 et R15).
-- sink (0-1) descend en plus le corps jusqu'au sol, pour l'articulation racine.
local function bend(state: State, name: string, rotation: CFrame, weight: number, sink: number?)
	local joint = state.joints[name]
	if not joint then
		return
	end
	local pivot = if joint:IsA("Motor6D") then joint.C0 else ((joint :: AnimationConstraint).Attachment0 :: Attachment).CFrame
	local offset = if sink then CFrame.new(0, -(2.5 + pivot.Position.Y) * sink, 0) * rotation else rotation
	local basis = pivot.Rotation;
	(joint :: any).Transform = (joint :: any).Transform:Lerp(basis:Inverse() * offset * basis, weight)
end

-- ---------- Araignee ----------

local function solveKnee(hip: Vector3, foot: Vector3, twist: number): (Vector3, Vector3)
	local delta = foot - hip
	local dist = math.clamp(delta.Magnitude, 1, THIGH + SHIN - 0.05)
	local dir = delta.Unit
	local normal = dir:Cross(Vector3.yAxis)
	normal = if normal.Magnitude > 1e-3 then normal.Unit else Vector3.xAxis
	local along = (THIGH ^ 2 - SHIN ^ 2 + dist ^ 2) / (2 * dist)
	local height = math.sqrt(math.max(THIGH ^ 2 - along ^ 2, 0))
	-- Le genou (rayon 0,6) reste au-dessus du sol : la torsion est limitee.
	local drop = (foot.Y + 0.6 - hip.Y - dir.Y * along) / math.max(height * math.sqrt(math.max(1 - dir.Y ^ 2, 0)), 1e-3)
	normal = CFrame.fromAxisAngle(dir, math.min(twist, math.acos(math.clamp(drop, -1, 1)))):VectorToWorldSpace(normal)
	return hip + dir * along + normal:Cross(dir) * height, normal
end

-- Un pied reste pose au sol et fait un pas quand il est trop loin ; les diagonales alternent.
local function updateFoot(state: State, i: number, home: Vector3, now: number): Vector3
	local hit = workspace:Raycast(home + Vector3.yAxis, Vector3.yAxis * -14, state.ray)
	local goal = if hit then hit.Position else home - Vector3.yAxis * 5
	local foot = state.feet[i]
	if not foot then
		foot = { pos = goal, from = goal, stepStart = nil }
		state.feet[i] = foot
	end
	local gap = (goal - foot.pos).Magnitude
	if foot.stepStart then
		local a = (now - foot.stepStart) / STEP_TIME
		if a >= 1 then
			foot.pos, foot.stepStart = goal, nil
		else
			foot.pos = foot.from:Lerp(goal, a) + Vector3.yAxis * math.sin(math.pi * a) * 0.9
		end
	elseif not hit or gap > 10 then
		foot.pos = goal
	elseif gap > STEP_DISTANCE then
		local others = if i == 1 or i == 4 then { 2, 3 } else { 1, 4 }
		local a, b = state.feet[others[1]], state.feet[others[2]]
		if not (a and a.stepStart) and not (b and b.stepStart) then
			foot.from, foot.stepStart = foot.pos, now
		end
	end
	return foot.pos
end

local function poseSpider(state: State, body: Body, t: number, now: number)
	local lift = ramp(t, 4.8, 5.6)
	local lead = body.root.AssemblyLinearVelocity * Vector3.new(0.15, 0, 0.15)
	for i, leg in LEGS do
		if t < leg.start then
			continue
		end
		hideLimb(state, leg.side, leg.kinds)
		local thigh, shin = ease(t, leg.start, leg.start + leg.grow), ease(t, leg.start + leg.grow, leg.start + 2 * leg.grow)
		local hip = body.torso.CFrame:PointToWorldSpace(leg.hip * body.torso.Size)
		local home = body.root.CFrame:PointToWorldSpace(leg.home * (1 + 0.2 * (1 - lift))) + lead
		-- Avant de se dresser, le genou traine au sol ; il passe au-dessus du corps en se dressant.
		local knee, normal = solveKnee(hip, updateFoot(state, i, home, now), math.pi * (1 - lift))
		local foot = state.feet[i].pos
		local thighCf = CFrame.lookAt(hip, knee, normal)
		local thighScale = Vector3.new(math.min(1, thigh * 1.5), math.min(1, thigh * 1.5), thigh)
		local flesh = show(state, "CuisseChair", `CuisseChair{i}`, thighCf, thighScale)
		show(state, "Cuisse", `Cuisse{i}`, thighCf, thighScale).Color = body.head.Color
		if i == 1 then
			glow(flesh, Color3.fromRGB(255, 40, 40), 14, 8 * (1 - ramp(t, leg.start + 0.3, leg.start + 1.6)))
		end
		local shinCf = CFrame.lookAt(hip:Lerp(knee, thigh), hip:Lerp(knee, thigh) + (foot - knee), normal)
		local shinScale = Vector3.new(math.min(1, shin * 1.5), math.min(1, shin * 1.5), shin)
		show(state, "Tibia", `Tibia{i}`, shinCf, shinScale).Color = body.head.Color
		show(state, "TibiaChair", `TibiaChair{i}`, shinCf, shinScale)
	end
end

-- ---------- Laser ----------

local function poseLaser(state: State, body: Body, t: number, now: number, target: Vector3?)
	local head = body.head.CFrame
	-- La tete du modele mesure 1,2 stud. En R6, la tete a une taille de 1 mais s'affiche a environ 1,2.
	local size = if body.head:IsA("MeshPart") then body.head.Size.Y / 1.2 else body.head.Size.Y
	local flicker = random:NextNumber(0.85, 1.15)
	local pain = ramp(t, 0.2, 0.7) * (1 - ramp(t, 2.6, 2.9)) * (if t > 1.4 then 1.25 else 0.85)
	show(state, "Eclats", "Eclats", head * CFrame.Angles(0, 0, random:NextNumber(-0.12, 0.12)), Vector3.one * size * pain * flicker)
	-- L'echelle part du centre de la tete : sous 0,92 les yeux sont encore sous la peau.
	local eyeScale = if t < 1.2 then 0 else 0.92 + 0.1 * ramp(t, 1.2, 2.4) + 0.05 * (flicker - 1)
	local eyes = show(state, "Yeux", "Yeux", head, Vector3.one * size * eyeScale)
	glow(eyes, Color3.fromRGB(255, 30, 30), 12, 5 * ramp(t, 0.2, 1.4) * flicker)

	local power = 0
	if t < READY then
		power = ramp(t, 2.4, 2.55) * (1 - ramp(t, 4, 4.2))
		target = (head * CFrame.new(0, 0, -0.6 * size)).Position + Vector3.yAxis * 60 -- rupture : vers le ciel
	elseif target then
		power = 1
	end
	local impact, struck = CFrame.identity, 0
	for i, x in { -0.22, 0.22 } do
		local from = head:PointToWorldSpace(Vector3.new(x, 0.1, -0.6) * size)
		local to = target or from + head.LookVector
		local hit = if power > 0 then workspace:Raycast(from, (to - from) * 1.02, state.ray) else nil
		if hit then
			to, struck = hit.Position, power
		end
		local cf = CFrame.lookAt(from, to)
		local length = math.max(0.1, (to - from).Magnitude)
		local width = power * flicker
		show(state, "Rayon", `Rayon{i}`, cf, Vector3.new(width, width, length))
		show(state, "RayonHalo", `RayonHalo{i}`, cf * CFrame.Angles(0, 0, now * 25 % (2 * math.pi)), Vector3.new(width, width, length))
		impact = CFrame.new(to)
		if i == 1 and hit and t >= READY and hit.Instance.Anchored then
			local last = state.stamps[#state.stamps]
			if not last or (last.cf.Position - to).Magnitude > 0.9 then
				stamp(state, "Brulure", to, hit.Normal, now, 8, random:NextNumber(0.6, 0.9))
			end
		end
	end
	local burst = show(state, "Impact", "Impact", impact * CFrame.Angles(random:NextNumber(0, 6), random:NextNumber(0, 6), 0),
		Vector3.one * struck * flicker)
	glow(burst, Color3.fromRGB(255, 90, 40), 16, 6 * struck * flicker)
end

local function bendLaser(state: State, t: number)
	local weight = ramp(t, 0, 0.4) * (1 - ramp(t, 4.7, 5))
	if weight == 0 then
		return
	end
	local burst, rest = ramp(t, 2.4, 2.55), ramp(t, 4.2, 4.7)
	local shake = if t < 2.4 then (if t > 1.4 then 0.14 else 0.04) else 0.03
	local jitter = function()
		return CFrame.Angles(random:NextNumber(-shake, shake), random:NextNumber(-shake, shake), random:NextNumber(-shake, shake))
	end
	for name, side in { RightShoulder = 1, LeftShoulder = -1 } do
		local hold = CFrame.Angles(0, 0, side * math.rad(25)) * CFrame.Angles(math.rad(150), 0, 0)
		local open = CFrame.Angles(0, 0, side * math.rad(115))
		bend(state, name, (hold:Lerp(open, burst) * jitter()):Lerp(CFrame.identity, rest), weight)
	end
	local neck = CFrame.Angles(math.rad(-25), 0, 0):Lerp(CFrame.Angles(math.rad(50), 0, 0), burst)
	bend(state, "Neck", (neck * jitter()):Lerp(CFrame.identity, rest), weight)
end

-- ---------- Lianes ----------

local function poseVines(state: State, body: Body, t: number, now: number, dt: number, target: Vector3?)
	local root, torso = body.root, body.torso
	local below = workspace:Raycast(root.Position, Vector3.yAxis * -6, state.ray)
	if below then
		if state.stampCount == 0 and t < 3 then
			for i = 1, 7 do -- floraison autour du corps tombe
				local angle, radius = i * 2.4, 1 + i * 0.45
				stamp(state, "Sol", below.Position + Vector3.new(math.cos(angle), 0, math.sin(angle)) * radius, below.Normal,
					now + 0.4 + i * 0.15, 7, random:NextNumber(0.7, 1.1))
			end
		elseif t > READY then
			local last = state.stamps[#state.stamps]
			if not last or (last.cf.Position - below.Position).Magnitude > 2.6 then
				stamp(state, "Sol", below.Position, below.Normal, now, 3, random:NextNumber(0.6, 0.9))
			end
		end
	end

	local bloom = if t < 3 then 0 else 0.5 + 0.5 * ease(t, 3, 4.2) -- les fleurs traversent la surface du corps
	show(state, "FleursTorse", "FleursTorse", torso.CFrame, torso.Size / Vector3.new(2, 2, 1) * bloom)
	show(state, "Bourgeon", "Bourgeon", torso.CFrame * CFrame.new(torso.Size * Vector3.new(0.28, 0.5, -0.2)),
		Vector3.one * ramp(t, 2, 2.6) * (1 + 0.12 * math.sin(now * 5)))
	for _, side in { "Left", "Right" } do
		for _, part in limbParts(state.character, side, if side == "Left" then { "Arm", "Leg" } else { "Leg" }) do
			local count = math.max(1, math.round(part.Size.Y / part.Size.X))
			local height = part.Size.Y / count
			for k = 1, count do
				show(state, "FleursMembre", `{part.Name}{k}`,
					part.CFrame * CFrame.new(0, (k - (count + 1) / 2) * height, 0) * CFrame.Angles(0, k * math.pi, 0),
					Vector3.new(part.Size.X, height, part.Size.Z) * bloom)
			end
		end
	end

	-- Le bras droit devient une liane qui s'etire jusqu'a la cible.
	local character = state.character
	local upper = character:FindFirstChild("Right Arm") or character:FindFirstChild("RightUpperArm")
	local lower = character:FindFirstChild("Right Arm") or character:FindFirstChild("RightHand")
	if not (upper and upper:IsA("BasePart") and lower and lower:IsA("BasePart")) or t < 3.6 then
		return
	end
	hideLimb(state, "Right", { "Arm", "Hand" })
	state.reach = math.clamp(state.reach + (if target then dt else -dt) * 5, 0, 1)
	state.reachTarget = target or state.reachTarget
	local top = upper.CFrame:PointToWorldSpace(Vector3.new(0, upper.Size.Y / 2, 0))
	local rest = lower.CFrame:PointToWorldSpace(Vector3.new(0, -lower.Size.Y / 2, 0))
	local tip = rest:Lerp(state.reachTarget, state.reach ^ 2)
	local cf = CFrame.lookAt(top, tip)
	local grow = ease(t, 3.6, 4.2)
	local width = upper.Size.X * grow * (1 - 0.25 * state.reach)
	-- La main depasse d'environ 1 stud : on arrete le bras avant la cible.
	local length = math.max(0.5, (tip - top).Magnitude - state.reach) * grow
	show(state, "Bras", "Bras", cf, Vector3.new(width, width, length))
	show(state, "Main", "Main", cf * CFrame.new(0, 0, -length), Vector3.one * width)
end

local function bendVines(state: State, t: number)
	local weight = 1 - ramp(t, 3.3, 3.6)
	if weight > 0 then
		local down = ramp(t, 0, 0.5) ^ 2 * (1 - TweenService:GetValue(ramp(t, 2.2, 3.3), Enum.EasingStyle.Sine, Enum.EasingDirection.InOut))
		bend(state, "Root", CFrame.Angles(math.rad(-80) * down, 0, 0), weight, down)
	end
end

-- ---------- visee du joueur local ----------

local function release(state: State)
	for _, instance in state.rope do
		instance:Destroy()
	end
	table.clear(state.rope)
	if state.aim then
		state.aim = nil
		local remote = ReplicatedStorage:FindFirstChild("MutationTarget")
		if remote and remote:IsA("RemoteEvent") then
			remote:FireServer(nil)
		end
	end
end

-- La liane accrochee en hauteur sert de corde : le joueur se balance tant qu'il maintient le bouton.
local function hook(state: State, root: BasePart, position: Vector3)
	local distance = (root.Position - position).Magnitude
	local from, to, rope = Instance.new("Attachment"), Instance.new("Attachment"), Instance.new("RopeConstraint")
	from.Parent = root
	to.Parent = workspace.Terrain
	to.WorldPosition = position
	rope.Attachment0, rope.Attachment1 = from, to
	rope.Length = distance
	rope.WinchEnabled = true
	rope.WinchTarget = distance * 0.6
	rope.WinchSpeed = 25
	rope.WinchForce = root.AssemblyMass * workspace.Gravity * 4
	rope.Parent = root
	state.rope = { from, to, rope }
end

local function aim(state: State, body: Body, t: number, now: number): Vector3?
	if state.character ~= player.Character then
		local target = state.character:GetAttribute("MutationTarget")
		return if typeof(target) == "Vector3" then target else nil
	end
	local camera = workspace.CurrentCamera
	if state.tag == "AraigneeMutation" or not pointer or not camera or t < READY then
		release(state)
		return nil
	end
	if state.tag == "LianesMutation" and state.aim then
		return state.aim -- la liane reste accrochee la ou elle a touche
	end
	local ray = camera:ScreenPointToRay(pointer.X, pointer.Y)
	local hit = workspace:Raycast(ray.Origin, ray.Direction * RANGE, state.ray)
	local target = if hit then hit.Position else ray.Origin + ray.Direction * RANGE
	if state.tag == "LianesMutation" and hit and hit.Instance.Anchored and target.Y > body.root.Position.Y + 4 then
		hook(state, body.root, target)
	end
	state.aim = target
	local remote = ReplicatedStorage:FindFirstChild("MutationTarget")
	if (state.tag == "LianesMutation" or now - state.lastSent > 0.1) and remote and remote:IsA("RemoteEvent") then
		state.lastSent = now
		remote:FireServer(target)
	end
	return target
end

UserInputService.InputBegan:Connect(function(input, processed)
	if not processed and (input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch) then
		pointer, pointerInput = input.Position, input
	end
end)
UserInputService.InputChanged:Connect(function(input)
	if pointer and (input == pointerInput or input.UserInputType == Enum.UserInputType.MouseMovement) then
		pointer = input.Position
	end
end)
UserInputService.InputEnded:Connect(function(input)
	if input == pointerInput or input.UserInputType == Enum.UserInputType.MouseButton1 then
		pointer, pointerInput = nil, nil
	end
end)

-- ---------- pose et retrait ----------

local function attach(tag: string, character: Instance)
	if not character:IsA("Model") then
		return
	end
	local template = ReplicatedStorage:WaitForChild(tag, 10)
	for _, name in PIECES_BY_TAG[tag] do
		local part = template and template:FindFirstChild(name, true)
		if not part or not part:IsA("MeshPart") then
			error(`{tag} : la piece "{name}" manque dans ReplicatedStorage.{tag} (reimporte le FBX sans fusionner les meshes)`)
		end
		local ratio = part.Size / PIECES[name].size
		if math.max(ratio.X, ratio.Y, ratio.Z) > 1.05 * math.min(ratio.X, ratio.Y, ratio.Z) then
			warn(`{tag} : axes incorrects sur "{name}", reimporte avec World Forward = Front et World Up = Top`)
		end
	end
	if not character:HasTag(tag) or not character:IsDescendantOf(workspace) then
		return -- retire pendant l'attente du modele
	end
	local visuals = Instance.new("Model")
	visuals.Name = `{tag}Visuels`
	visuals.Parent = character
	local ray = RaycastParams.new()
	ray.FilterDescendantsInstances = { character }
	ray.FilterType = Enum.RaycastFilterType.Exclude
	local start = character:GetAttribute("MutationStart")
	table.insert(states, {
		tag = tag,
		template = template :: Instance,
		character = character,
		start = if type(start) == "number" then start else workspace:GetServerTimeNow(),
		visuals = visuals,
		parts = {},
		joints = {},
		hidden = {},
		feet = {},
		stamps = {},
		stampCount = 0,
		reach = 0,
		reachTarget = Vector3.zero,
		aim = nil,
		lastSent = 0,
		rope = {},
		ray = ray,
	})
end

local function detach(tag: string, character: Instance)
	for i = #states, 1, -1 do
		local state = states[i]
		if state.tag == tag and state.character == character then
			table.remove(states, i)
			release(state)
			for part, transparency in state.hidden do
				part.Transparency = transparency
			end
			state.visuals:Destroy()
		end
	end
end

for tag in PIECES_BY_TAG do
	CollectionService:GetInstanceAddedSignal(tag):Connect(function(character)
		attach(tag, character)
	end)
	CollectionService:GetInstanceRemovedSignal(tag):Connect(function(character)
		detach(tag, character)
	end)
	for _, character in CollectionService:GetTagged(tag) do
		task.spawn(attach, tag, character)
	end
end

-- Les articulations se posent apres l'Animator et avant la physique.
RunService.PreSimulation:Connect(function()
	local now = workspace:GetServerTimeNow()
	for _, state in states do
		if state.tag == "AraigneeMutation" then
			continue
		end
		if next(state.joints) == nil then
			for _, joint in state.character:GetDescendants() do
				if joint:IsA("Motor6D") or joint:IsA("AnimationConstraint") then
					local name = joint.Name:gsub(" ", "")
					state.joints[if name == "RootJoint" then "Root" else name] = joint
				end
			end
		end
		if state.tag == "LaserMutation" then
			bendLaser(state, now - state.start)
		else
			bendVines(state, now - state.start)
		end
	end
end)

RunService.PreRender:Connect(function(dt)
	local now = workspace:GetServerTimeNow()
	for _, state in states do
		local character = state.character
		local root = character:FindFirstChild("HumanoidRootPart")
		local torso = character:FindFirstChild("UpperTorso") or character:FindFirstChild("Torso")
		local head = character:FindFirstChild("Head")
		if root and root:IsA("BasePart") and torso and torso:IsA("BasePart") and head and head:IsA("BasePart") then
			local body: Body = { root = root, torso = torso, head = head }
			local t = now - state.start
			local target = aim(state, body, t, now)
			if state.tag == "AraigneeMutation" then
				poseSpider(state, body, t, now)
			elseif state.tag == "LaserMutation" then
				poseLaser(state, body, t, now, target)
			else
				poseVines(state, body, t, now, dt, target)
			end
			updateStamps(state, now)
		end
	end
end)
