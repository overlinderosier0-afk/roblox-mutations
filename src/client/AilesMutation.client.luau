--!strict
-- Mutation "Ailes" : LocalScript a placer dans StarterPlayer > StarterPlayerScripts.
-- Le modele importe depuis Ailes_Mutation.fbx doit etre dans ReplicatedStorage et s'appeler "AilesMutation".
-- Cote serveur, pour declencher la mutation sur un personnage :
--     character:SetAttribute("AilesStart", workspace:GetServerTimeNow())
--     character:AddTag("AilesMutation")
-- Retirer le tag enleve les ailes.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

type Segment = {
	name: string, len: number, raise: number, fold: number, flap: number, bone: number, feather: number,
	boneSize: Vector3, boneOffset: Vector3, featherSize: Vector3, featherOffset: Vector3,
}
type Wings = { start: number, model: Instance, parts: { [string]: MeshPart } }

-- DATA BEGIN (genere par source/ailes_build.py, ne pas modifier a la main)
local SEGMENTS: { Segment } = {
	{ name = "Arm", len = 2.2, raise = 57, fold = 75, flap = 12, bone = 2.0, feather = 3.6,
		boneSize = Vector3.new(2.6100, 0.5850, 0.5563), boneOffset = Vector3.new(-1.0050, 0.0000, 0.0200),
		featherSize = Vector3.new(3.0298, 2.6245, 0.3472), featherOffset = Vector3.new(-1.0468, -1.1822, 0.0000) },
	{ name = "Fore", len = 2.4, raise = -20, fold = -12, flap = 8, bone = 2.4, feather = 3.8,
		boneSize = Vector3.new(2.6400, 0.4335, 0.3332), boneOffset = Vector3.new(-1.2000, 0.0355, -0.0198),
		featherSize = Vector3.new(3.8697, 3.2525, 0.3539), featherOffset = Vector3.new(-1.9179, -1.4655, 0.0002) },
	{ name = "Hand", len = 1.6, raise = -12, fold = -10, flap = 8, bone = 2.8, feather = 4.0,
		boneSize = Vector3.new(2.0016, 0.3503, 0.2389), boneOffset = Vector3.new(-0.8808, 0.0774, -0.0164),
		featherSize = Vector3.new(4.7169, 3.2498, 0.3559), featherOffset = Vector3.new(-2.3904, -1.3591, -0.0001) },
}
local HALO_SIZE = Vector3.new(1.5600, 0.1039, 1.5600)
local THORNS_SIZE, THORNS_OFFSET = Vector3.new(2.0555, 0.5369, 2.0555), Vector3.new(-0.0000, 0.2084, 0.0000)
-- DATA END

local TAG = "AilesMutation"
local OPEN_START, OPEN_END = 5.6, 6.3 -- les ailes se deploient, le halo disparait
local FLAP_SPEED = 4
local GOLD, RED = Color3.fromRGB(255, 200, 90), Color3.fromRGB(255, 40, 60)

local template = ReplicatedStorage:WaitForChild("AilesMutation")
local active: { [Model]: Wings } = {}

local function ease(t: number, from: number, to: number): number
	local x = math.clamp((t - from) / (to - from), 0, 1)
	return TweenService:GetValue(x, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
end

-- Les tailles viennent des donnees Blender : l'echelle choisie a l'import n'a donc pas d'effet.
local function place(part: MeshPart, cf: CFrame, size: Vector3, offset: Vector3, scale: Vector3)
	part.Transparency = if math.min(scale.X, scale.Y, scale.Z) < 0.02 then 1 else 0
	part.Size = size * scale
	part.CFrame = cf * CFrame.new(offset * scale)
end

local function poseWing(wings: Wings, torso: BasePart, t: number, prefix: string, side: number)
	local open = ease(t, OPEN_START, OPEN_END)
	local mirror = Vector3.new(-side, 1, 1) -- les donnees decrivent l'aile gauche (side = -1)
	local size = torso.Size
	local cf = torso.CFrame
		* CFrame.new(side * 0.17 * size.X, 0.3 * size.Y, 0.5 * size.Z)
		* CFrame.Angles(0, -side * math.rad(20), 0)
	for i, seg in SEGMENTS do
		local bone, feather = ease(t, seg.bone, seg.bone + 0.6), ease(t, seg.feather, seg.feather + 1.4)
		local angle = seg.fold + (seg.raise - seg.fold) * open
			+ seg.flap * open * math.sin(t * FLAP_SPEED - (i - 1) * 0.7)
		cf *= CFrame.Angles(0, 0, side * math.rad(angle))
		place(wings.parts[`{prefix}_{seg.name}_Bone`], cf, seg.boneSize, seg.boneOffset * mirror, Vector3.new(bone, 1, 1))
		-- Bras : les plumes poussent hors de l'os. Main : l'eventail grandit depuis le poignet.
		local grow = if i == #SEGMENTS then Vector3.one * feather else Vector3.new(1, feather, feather)
		place(wings.parts[`{prefix}_{seg.name}_Feathers`], cf, seg.featherSize, seg.featherOffset * mirror, grow)
		cf *= CFrame.new(side * seg.len * bone, 0, 0)
	end
end

local function poseHalo(wings: Wings, head: BasePart, t: number)
	local gone = 1 - ease(t, OPEN_START, OPEN_END)
	local cf = head.CFrame * CFrame.new(0, head.Size.Y / 2 + 0.6, 0) * CFrame.Angles(0, t, 0)
	local halo = wings.parts.Halo
	halo.Color = GOLD:Lerp(RED, math.clamp((t - 1.3) / 0.5, 0, 1))
	place(halo, cf, HALO_SIZE, Vector3.zero, Vector3.one * math.max(0, math.min(ease(t, 0, 0.6), gone)))
	place(wings.parts.HaloThorns, cf, THORNS_SIZE, THORNS_OFFSET,
		Vector3.one * math.max(0, math.min(ease(t, 1.5, 2), gone)))
end

local function attach(character: Instance)
	if not character:IsA("Model") or active[character] then
		return
	end
	local model = template:Clone()
	local parts: { [string]: MeshPart } = {}
	for _, part in model:GetDescendants() do
		if part:IsA("MeshPart") then
			part.Anchored = true
			part.CanCollide = false
			part.CanTouch = false
			part.CanQuery = false
			part.Transparency = 1
			parts[part.Name] = part
		end
	end
	local missing = {}
	for _, seg in SEGMENTS do
		for _, name in { `L_{seg.name}_Bone`, `L_{seg.name}_Feathers`, `R_{seg.name}_Bone`, `R_{seg.name}_Feathers` } do
			if not parts[name] then
				table.insert(missing, name)
			end
		end
	end
	for _, name in { "Halo", "HaloThorns" } do
		if not parts[name] then
			table.insert(missing, name)
		end
	end
	if #missing > 0 then
		model:Destroy()
		error(`AilesMutation : pieces absentes du modele importe : {table.concat(missing, ", ")}`)
	end
	local ratio = parts.L_Fore_Feathers.Size / SEGMENTS[2].featherSize
	if math.max(ratio.X, ratio.Y, ratio.Z) > 1.05 * math.min(ratio.X, ratio.Y, ratio.Z) then
		warn("AilesMutation : axes incorrects, reimporte le FBX avec World Forward = Front et World Up = Top")
	end
	parts.Halo.Material = Enum.Material.Neon
	model.Parent = character
	local start = character:GetAttribute("AilesStart")
	active[character] = {
		start = if type(start) == "number" then start else workspace:GetServerTimeNow(),
		model = model,
		parts = parts,
	}
end

local function detach(character: Instance)
	local wings = active[character :: Model]
	if wings then
		active[character :: Model] = nil
		wings.model:Destroy()
	end
end

CollectionService:GetInstanceAddedSignal(TAG):Connect(attach)
CollectionService:GetInstanceRemovedSignal(TAG):Connect(detach)
for _, character in CollectionService:GetTagged(TAG) do
	task.spawn(attach, character)
end

RunService.PreRender:Connect(function()
	local now = workspace:GetServerTimeNow()
	for character, wings in active do
		local torso = character:FindFirstChild("UpperTorso") or character:FindFirstChild("Torso")
		local head = character:FindFirstChild("Head")
		if torso and torso:IsA("BasePart") and head and head:IsA("BasePart") then
			local t = now - wings.start
			poseWing(wings, torso, t, "L", -1)
			poseWing(wings, torso, t, "R", 1)
			poseHalo(wings, head, t)
		end
	end
end)
