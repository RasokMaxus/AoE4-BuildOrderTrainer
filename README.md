# Build Order Trainer (Age of Empires IV)

A game mode that plays like the game's own **Standard** mode and adds an in-game panel that follows a build order
for you, using your real game state. Inspired by the build order tools StarCraft II players use.

- Shows the current step's instructions with the game's own icons, plus the next step.
- Compares your villagers, villagers per resource (food, wood, gold, stone) and age with the build's targets:
  green when you're on target, orange when you're not.
- Advances by itself as you reach each step, and records when you did, so **Times** shows each step's target time,
  your time and the difference.
- Starts paused (lobby option **Start Paused**, on by default) so you can pick your build first. Single player only:
  multiplayer matches start normally (the game's multiplayer pause is not available to mods outside Crucible).
- Remembers the last build you used for each civilization, and where you put the panel.
- Ships with community build orders from [aoe4guides.com](https://aoe4guides.com) for every civilization.
- Same lobby settings as Standard (win conditions, starting resources and age, map state, scores, reveal on
  elimination). The panel only reads the game and never changes the match, so it's safe in multiplayer.

## Playing

Pick **Build Order Trainer** as the game mode in a skirmish or custom lobby. The panel appears top right:

| Control | What it does |
|---|---|
| `<` `>` under the title | Switch between the builds for the civilization you're playing |
| **Start** | Starts the game when it began paused |
| `< Step` / `Step >` | Look at earlier or later steps. `< Step` stops following your game until you press `Step >` |
| **Move** | Shows arrow buttons to move the panel; **Lock** saves the position |
| **Hide** / **Show** | Collapse or expand the panel |
| **Times** | The table of target times, your times and the difference. Times with `~` are estimates (see below) |

## Adding your own build orders

The published mod contains the builds that were included when it was built. Mod scripts in AoE4 can't read files
or go online, so adding builds means building your own copy of the mod. It takes a few minutes:

1. **Download** the latest `AoE4-BuildOrderTrainer-*.zip` from
   [Releases](https://github.com/RasokMaxus/AoE4-BuildOrderTrainer/releases) (or **Code → Download ZIP**) and unzip
   it, for example to `Documents\Build Order Trainer`.
2. **Install Python 3** from [python.org](https://www.python.org/downloads/) if you don't have it (the importer is a
   small Python script; the default installer includes the `py` launcher it uses).
3. **Import builds:** double-click **`Import builds.bat`**, paste an aoe4guides.com build link (for example
   `https://aoe4guides.com/builds/...`) and press Enter. Each link is downloaded and added right away. Press Enter on
   an empty line when you're done. Importing the same link again updates that build.
   - To remove a build, delete its file in the `builds` folder and run the bat again with no links.
   - Any build order in the [RTS Overlay](https://github.com/CraftySalamander/RTS_Overlay) AoE4 JSON format dropped
     into `builds` by hand also works.
4. **Build the mod:** open `Build Order Trainer.aoe4mod` in the AoE4 **Content Editor** (installed with the game:
   `EssenceEditor.exe` in the game folder) and click **Build**. If the editor was already open, close the mod without
   saving and reopen it first, because it only reads files when a mod is opened.
5. **Restart the game** (local mods are only found at startup) and pick **Build Order Trainer** in the lobby.

Your copy is a local mod on your PC only. To play it together, everyone in the match needs exactly the same build:
send them the folder `Documents\My Games\Age of Empires IV\mods\extension\local\Build Order Trainer\`.

## How it works

- **Info texts:** the notes a build's author adds under a step or at the end of an age (the (i) rows on aoe4guides.com)
  are shown with that step. The site's overlay download leaves them out, so the importer fetches them separately.
  For builds imported before this, run `py -3 tools/import_aoe4guides.py --gameplans` once. Rows that are blank on the
  site are skipped.
- **Step progress:** a step is reached when you have its villager count and age (or, for a step that asks for
  nothing more, when its target time passes). A step's instructions appear as soon as you're past the step before it,
  so instructions written either as "do this at 7 villagers" or as "next 3 villagers go to gold" both show in time.
  Each step stays on screen for at least a few seconds, so none flash by when you're ahead.
- **Estimated times (`~`):** when a build's author didn't give a time for every step, the missing ones are estimated
  the same way aoe4guides.com does: spread between the stated times by villager count, and projected a little past
  the last one.
- **Icons:** aoe4guides icon names are matched to the game's own icons (`tools\icon_map.json`, about 93% of all
  icon names). Anything without a match shows as `[word]`.

## Files

| Path | What |
|---|---|
| `Import builds.bat` | Download builds from aoe4guides.com and add them to the mod |
| `builds\` | Build orders (RTS Overlay JSON). Each file keeps its author and source link |
| `assets\scar\winconditions\Build Order Trainer.scar` | Game mode entry: imports the game's Standard mode unchanged |
| `assets\scar\winconditions\Build Order Trainer.rdo` | Lobby options (generated by `tools\gen_options.py`) |
| `assets\scar\buildorder\bot_trainer.scar` | The panel and step logic |
| `assets\scar\buildorder\bot_builds.scar` | Build data generated from `builds\` (don't edit by hand) |
| `tools\import_aoe4guides.py` | The importer behind the bat (uses the site's public API) |
| `tools\convert_builds.py` | Converts `builds\*.json` into `bot_builds.scar`, fills in estimated times and icons |
| `tools\make_icon_map.py`, `tools\names_to_icons.py`, `tools\list_sga.py` | Rebuild the icon map after a game patch (see each script's header) |
| `tools\mock_trainer.py` | Developer tests on a mock engine (needs the `lupa` Python package) |
| `tools\art\make_thumb.py` | Makes the mod image (`assets\mod.png`) from an in-game screenshot, using the game's own fonts |

## Credits

- Build orders: [aoe4guides.com](https://aoe4guides.com) and their authors (named in each file in `builds\`),
  downloaded through the site's public API.
- Build order format: [RTS Overlay](https://github.com/CraftySalamander/RTS_Overlay) by CraftySalamander.
- Mod by Alexhandr ([RasokMaxus](https://github.com/RasokMaxus)).

## License

GPLv3, see [LICENSE.md](LICENSE.md). Age of Empires IV is a trademark of Microsoft; this is an unofficial fan mod.
