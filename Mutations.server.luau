--!strict
-- Script a placer dans ServerScriptService. Il fait deux choses :
--   1. dresse le corps de l'Araignee sur ses pattes ;
--   2. montre aux autres joueurs ou vise le Laser ou la Liane.
-- Aucun degat ici : a ajouter cote serveur selon les regles du jeu.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local LIFT = 2 -- studs
local LIFT_DELAY = 4.8 -- moment ou les pattes se dressent dans Mutations.client.luau
local MAX_RANGE = 260 -- portee du client (200) + recul de la camera
local MIN_INTERVAL = 0.05

local lifted: { [Instance]: Humanoid } = {}

local function lift(character: Instance)
	local start = character:GetAttribute("MutationStart")
	local elapsed = if type(start) == "number" then workspace:GetServerTimeNow() - start else 0
	task.wait(math.max(0, LIFT_DELAY - elapsed))
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if humanoid and character:HasTag("AraigneeMutation") and not lifted[character] then
		lifted[character] = humanoid
		humanoid.HipHeight += LIFT
	end
end

CollectionService:GetInstanceAddedSignal("AraigneeMutation"):Connect(lift)
CollectionService:GetInstanceRemovedSignal("AraigneeMutation"):Connect(function(character)
	local humanoid = lifted[character]
	if humanoid then
		lifted[character] = nil
		humanoid.HipHeight -= LIFT
	end
end)
for _, character in CollectionService:GetTagged("AraigneeMutation") do
	task.spawn(lift, character)
end

local remote = Instance.new("RemoteEvent")
remote.Name = "MutationTarget"
remote.Parent = ReplicatedStorage

local lastShot: { [Player]: number } = {}
Players.PlayerRemoving:Connect(function(player)
	lastShot[player] = nil
end)

remote.OnServerEvent:Connect(function(player: Player, target: unknown)
	local character = player.Character
	if not character or not (character:HasTag("LaserMutation") or character:HasTag("LianesMutation")) then
		return
	end
	if target == nil then
		character:SetAttribute("MutationTarget", nil)
		return
	end
	local now = os.clock()
	if typeof(target) ~= "Vector3" or now - (lastShot[player] or 0) < MIN_INTERVAL then
		return
	end
	-- "not (x <= max)" rejette aussi NaN
	if not ((target - character:GetPivot().Position).Magnitude <= MAX_RANGE) then
		return
	end
	lastShot[player] = now
	character:SetAttribute("MutationTarget", target)
end)
