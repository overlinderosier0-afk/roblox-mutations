# Projet Roblox — instructions Claude Code

Langage : Luau (pas Lua, pas JavaScript)

Structure :
  src/server/  → ServerScriptService
  src/client/  → StarterPlayerScripts
  src/shared/  → ReplicatedStorage

Conventions de nommage :
  *.server.luau  = Script serveur
  *.client.luau  = LocalScript
  *.luau         = ModuleScript

Règles :
  - RemoteEvents pour le client-serveur
  - task.wait(), jamais wait()
  - Ne jamais faire confiance au client :
    le serveur valide les valeurs
  - Instance.new() : Parent assigné en dernier
