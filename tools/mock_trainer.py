import sys
import lupa.lua53 as L

import os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "scar") + "/"
lua = L.LuaRuntime()
g = lua.globals()

lua.execute(r'''
STATE = { time = 0, vil = 6, age = 1, food = 6, wood = 0, gold = 0, stone = 0, race = "english", replay = false }
LOG = {}
MODULES = {}
RT_Food, RT_Wood, RT_Gold, RT_Stone, CT_Personnel, MTF_FFA8 = 1, 2, 3, 4, 0, 99
UNREG = {}
function Core_RegisterModule(n) table.insert(MODULES, n) end
function Core_UnregisterModule(n) UNREG[n] = true end
function Game_HasMatchTypeFlag(f) return false end
_match = { options = {} }
function StandardMode_OnGameSetup() table.insert(LOG, "orig setup") end
function import(p) end
function UI_IsReplay() return STATE.replay end
function UI_CreateCommand(n) return "cmd:" .. n end
function UI_CreateDataContext(t) return t end
UI_ADDED = 0
function UI_AddChild(a, b, name, opts) UI_ADDED = UI_ADDED + 1; assert(opts.Xaml and #opts.Xaml > 100); XAML = opts.Xaml end
DC = nil
CALLS = {}
HUMANS = 1
SIMRATE = 8
function Misc_GetSimRate() return SIMRATE end
function Game_AddScheduledMPPause(f, st) CALLS.mppause = st end
function Game_RequestDisableMPPause() CALLS.mpready = true end
function Misc_GetSimDefaultStepsPerSecond() return 8 end
function Misc_SetSimRate(r) CALLS.rate = r; SIMRATE = r; if r < 1 then CALLS.simpause = (CALLS.simpause or 0) + 1 end end
function World_GetPlayerCount() return 2 end
function World_GetPlayerAt(i) return i end
function World_GetGameTicks() return 0 end
ONESHOTS = {}
function Rule_AddOneShot(f, d) table.insert(ONESHOTS, f) end
function Player_IsHuman(p) return p <= HUMANS end
STORE = {}; DISK = {}
function UI_Remove(n) if UI_ADDED > 0 then UI_ADDED = UI_ADDED - 1 end end
function Game_StoreTableData(id, t) STORE[id] = t end
function Game_SaveBinaryDataStore(id, path, v) DISK[id] = STORE[id] end
function Game_LoadBinaryDataStore(id, path, v) STORE[id] = DISK[id] end
function Game_RetrieveTableData(id, clear) return STORE[id] end
function UI_SetDataContext(name, dc) DC = dc end
function Game_GetLocalPlayer() return "P1" end
function Player_GetRaceName(p) return STATE.race end
RULES = {}
function Rule_AddInterval(f, s) table.insert(RULES, f) end
function World_GetGameTime() return STATE.time end
function Player_GetEntityCountByUnitType(p, t) assert(t == "villager"); return STATE.vil end
function Player_GetCurrentPopulation(p, c) return STATE.vil + 1 end
function Player_GetCurrentPopulationCap(p, c) return 20 end
function Player_GetCurrentAge(p) return STATE.age end
function Player_GetNumGatheringSquads(p, r)
  return ({ STATE.food, STATE.wood, STATE.gold, STATE.stone })[r]
end
''')

for f in ["winconditions/Build Order Trainer.scar", "buildorder/bot_builds.scar", "buildorder/bot_trainer.scar"]:
    lua.execute(open(ROOT + f, encoding="utf-8").read())

# Icon pieces from a real imported build (HRE) before narrowing to the test build.
lua.execute('HRE = nil; for _, b in ipairs(BOT_BUILDS) do if string.find(b.name, "Feudal Aggro Into Castle", 1, true) then HRE = b end end')
if lua.eval('HRE ~= nil'):
    lua.execute('L = BOT_Lines(HRE.steps[3])')
    ICONTEST = (lua.eval('L[1].segs[1].is_icon'), lua.eval('L[1].segs[1].icon'), lua.eval('L[1].segs[3].text'))
else:
    ICONTEST = None
# A fixed English test build (independent of what is in builds/) so step numbers are known.
lua.execute(r'''BOT_BUILDS = { { civ = "English", name = "TEST sample (not a real build)", author = "", source = "", steps = {
  { vil = 6, pop = -1, age = 1, food = 6, wood = 0, gold = 0, stone = 0, builder = 0, time = 0, notes = { "All 6 on sheep" } },
  { vil = 8, pop = -1, age = 1, food = 6, wood = 2, gold = 0, stone = 0, builder = 0, time = 40, notes = { "New villagers to wood" } },
  { vil = 8, pop = -1, age = 1, food = 6, wood = 1, gold = 0, stone = 0, builder = 1, time = nil, notes = { "House" } },
  { vil = 10, pop = -1, age = 1, food = 8, wood = 2, gold = 0, stone = 0, builder = 0, time = 80, notes = { "Food" } },
  { vil = 12, pop = -1, age = 1, food = 8, wood = 2, gold = 2, stone = 0, builder = 0, time = 120, notes = { "Gold" } },
  { vil = 12, pop = -1, age = 2, food = 8, wood = 2, gold = 2, stone = 0, builder = 0, time = nil, notes = { "Feudal" } },
} } }''')

fails = 0
def check(cond, msg):
    global fails
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails += 1

lua.execute('StandardMode_OnGameSetup()')
check(lua.eval('UNREG.Regicide == true'), "Regicide unregistered when no win options")
lua.execute('BOTrainer_OnGameSetup(); BOTrainer_Start()')
check(lua.eval('UI_ADDED') == 1, "panel created once")
import xml.dom.minidom
try:
    xml.dom.minidom.parseString(lua.eval('XAML')); check(True, "panel XAML is well-formed XML")
except Exception as e:
    check(False, "panel XAML is well-formed XML: %s" % e)
check(lua.eval('DC.step_label') == "STEP 1 / 6", "starts on step 1: " + str(lua.eval('DC.step_label')))
print("  ", lua.eval('DC.subtitle'))
print("  ", lua.eval('DC.target_line'))
print("  ", lua.eval('DC.you_line'))

def tick(**kw):
    for k, v in kw.items():
        lua.globals().STATE[k] = v
    lua.execute('RULES[1]()')
    return lua.eval('DC.step_label')

check(lua.eval('DC.show_summary') == False, "Times closed by default")
check(lua.eval('#DC.summary_rows') == 1, "Times shows only the rows reached so far (1 at the start)")
check(tick(time=30, vil=7) == "STEP 2 / 6", "7th villager -> shows step 2 (its notes lead to 8 vil)")
check(lua.eval('BOT.reached[2]') is None and lua.eval('DC.step_time') == "target 0:40", "step 2 not timed until 8 vil")
check(tick(time=45, vil=8, wood=2) == "STEP 3 / 6", "8 vil at 0:45 -> step 2 reached, step 3 (same count, no time) shown")
check(lua.eval('BOT.reached[2]') == 45, "step 2 time = 0:45 (when 8 vil reached)")
check(lua.eval('DC.t.vil') == "8" and lua.eval('DC.y.wood') == "2", "target/you cells filled")
lua.execute('BOT_Cmd_StepBack()')
check(lua.eval('DC.step_label') == "STEP 2 / 6" and lua.eval('DC.paused'), "< Step -> step 2, paused")
check(lua.eval('DC.delta') == "+0:05" and lua.eval('DC.late') == True, "5 s late shows +0:05 in orange (no grace)")
check("you 0:45" in lua.eval('DC.step_time'), "time line says 'you': " + lua.eval('DC.step_time'))
check(tick(time=60, vil=9) == "STEP 2 / 6", "paused: stays on step 2")
lua.execute('BOT_Cmd_StepNext()')
check(lua.eval('DC.step_label') == "STEP 3 / 6" and lua.eval('BOT.reached[3]') is None, "Step > moves the view only, records no time")
check(tick(time=85, vil=10) == "STEP 4 / 6", "10 vil: steps 3 and 4 reached, view moves one step")
check(lua.eval('BOT.reached[3]') == 85 and lua.eval('BOT.reached[4]') == 85, "steps 3 and 4 both get the real time 1:25")
check(tick(time=86, vil=11) == "STEP 4 / 6", "11th villager: step 5 may show, but stays on 4 for a few seconds")
check(tick(time=89) == "STEP 5 / 6", "then shows step 5")
check(lua.eval('BOT.reached[5]') is None, "step 5 not timed until 12 vil")
check(tick(time=130, vil=12) == "STEP 6 / 6", "12 vil: step 5 reached, step 6 (age up, same count) shown")
check(lua.eval('BOT.reached[5]') == 130, "step 5 time = 2:10")
check(tick(time=240, age=2) == "STEP 6 / 6", "feudal -> step 6 reached")
print(lua.eval('DC.summary'))
check("+0:05" in lua.eval('DC.summary') and "+0:10" in lua.eval('DC.summary'), "deltas for steps 2/4 and 5")
check(lua.eval('#DC.summary_rows') == 6 and lua.eval('DC.summary_rows[2].late') == True, "Times table rows built (6), late flagged")

# Switching build mid-match -> step 1 paused; Step > catches up without inventing times
lua.execute('BOT_Cmd_NextBuild()')
check(lua.eval('DC.step_label') in ("STEP 1 / 6", "STEP 2 / 6") and not lua.eval("DC.paused"), "switching build mid-match: starts at the beginning, still following")
for t in range(250, 272):
    tick(time=t)
check(lua.eval('DC.step_label') == "STEP 6 / 6", "catches up step by step to 6")
check(lua.eval('BOT.reached[4]') == False, "catch-up records no times")
lua.execute('BOT_Cmd_Toggle()')
check(lua.eval('DC.toggle_label') == "Show", "Hide button becomes Show")

# Other civ
lua.execute('STATE.race = "french"; BOT_Init(); BOT_Tick()')
check(lua.eval("#BOT.order") == 0 and "No build orders for French" in lua.eval("DC.subtitle"), "other civ: no builds listed, message names the civ")

# No builds
lua.execute('BOT_BUILDS = {}; BOT_Init(); BOT_Tick()')
check("No build orders" in lua.eval('DC.subtitle'), "no builds message")

# Errors are caught
lua.execute('BOT_BUILDS = { { civ = "English", name = "x", steps = { {vil=6, age=1} , {vil="bad", age=1} } } }; STATE.race="english"; BOT_Init(); BOT_Cmd_StepNext()')
check("Trainer error" in lua.eval('DC.subtitle'), "error is shown, not thrown")

# Times open by default, panel top right
check(lua.eval('BOT.dc.show_summary') == False, "Times still closed (default off)")
check('Margin="0,70,12,0"' in lua.eval('XAML') and 'HorizontalAlignment="Right"' in lua.eval('XAML'), "panel starts top right")
lua.execute('BOT_Cmd_Move(); BOT_Cmd_NudgeLeft(); BOT_Cmd_NudgeDown()')
check('Margin="0,110,52,0"' in lua.eval('XAML') and lua.eval('UI_ADDED') == 1, "nudge rebuilds panel at new spot (one panel)")
lua.execute('BOT_Cmd_NudgeRight(); BOT_Cmd_NudgeRight()')
check(lua.eval('BOT.pos.x') == 0, "cannot move past the right edge")
lua.execute('BOT_Cmd_Lock()')
check(lua.eval('BOT.dc.move_mode') == False and lua.eval('DISK.BuildOrderTrainerSettings.y') == 110, "Lock hides arrows and saves position")
lua.execute('BOT.pos = { x = 12, y = 70 }; BOT_LoadSettings()')
check(lua.eval('BOT.pos.y') == 110 and lua.eval('BOT.pos.x') == 0, "next match loads saved position")

if ICONTEST:
    check(ICONTEST[0] == True and ICONTEST[1].endswith("icons/common/orders/rally.png") and ICONTEST[2] == "until",
          "note pieces: icon, icon, word (HRE step 3: [rally][food] until [Age II])")
lua.execute('PL = BOT_Lines({ notes = { "All 6 on sheep" } })'); check(lua.eval('#PL[1].segs') == 4 and lua.eval('PL[1].segs[4].text') == 'sheep', "plain notes split into word pieces")

# ---- Start paused ----
lua.execute('BOT_BUILDS = { { civ = "English", name = "A", steps = { {vil=6,age=1,food=6,wood=0,gold=0,stone=0,notes={}} } }, { civ = "English", name = "B", steps = { {vil=6,age=1,food=6,wood=0,gold=0,stone=0,notes={}} } } }')
lua.execute('STATE.race = "english"; STATE.time = 0; CALLS = {}; HUMANS = 1; UI_ADDED = 0; BOT.is_ui_created = false; ONESHOTS = {}; BOTrainer_Start()')
check(lua.eval('CALLS.simpause') is None and lua.eval('UI_ADDED') == 1 and lua.eval('BOT.dc.is_waiting') == True, 'solo: panel and Start box first, not frozen yet')
lua.execute('ONESHOTS[1]()')
check(lua.eval('CALLS.simpause') == 1 and lua.eval('BOT.dc.is_waiting') == True, "solo: slows with Misc_SetSimRate(BOT_PAUSE_RATE), shows Start box")
lua.execute('ONESHOTS = {}; BOT_Cmd_NextBuild()')
check(lua.eval('CALLS.rate') == 8 and lua.eval('#ONESHOTS') == 1, "solo paused: a click releases the game for one step")
lua.execute('ONESHOTS[1]()')
check(lua.eval('CALLS.rate') == 0.01 and lua.eval('BOT.dc.is_waiting') == True, "solo paused: next step freezes again, box stays")
lua.execute('BOT_Cmd_StartGame()')
check(lua.eval('CALLS.rate') == 8 and lua.eval('BOT.dc.is_waiting') == False, "solo: Start restores default sim rate, box closes")
lua.execute('CALLS = {}; HUMANS = 2; STATE.time = 0; ONESHOTS = {}; BOTrainer_Start(); for _, f in ipairs(ONESHOTS) do f() end')
check(lua.eval('CALLS.mppause') is None and lua.eval('CALLS.simpause') is None and lua.eval('CALLS.rate') is None and lua.eval('BOT.dc.is_waiting') == False,
      "multiplayer: no pause (single player only), no Start box")
lua.execute('UI_ADDED = 1; BOTrainer_OnGameSetup()')
check(lua.eval('UI_ADDED') == 0, "match setup removes a leftover panel")
lua.execute('CALLS = {}; _match.options.section_starting_conditions = { option_bot_start_paused = false }; BOTrainer_Start()')
check(lua.eval('CALLS.simpause') is None and lua.eval('CALLS.mppause') is None and lua.eval('BOT.dc.is_waiting') == False, "lobby option off: no pause")
_ = lua.execute('_match.options.section_starting_conditions = nil')
# ---- Remember build per civ ----
lua.execute('DISK = {}; BOT.last = {}; BOT_Init(); BOT_Cmd_NextBuild()')
check(lua.eval('BOT_CurrentBuild().name') == "B" and lua.eval('DISK.BuildOrderTrainerSettings.last.english') == "B", "switching build saves it for the civ")
lua.execute('BOT_Cmd_StepNext(); BOT.last = {}; BOT_LoadSettings(); BOT_Init()')
check(lua.eval('BOT_CurrentBuild().name') == "B" and lua.eval('BOT.step') == 1, "next match starts on the saved build, at step 1")

# Estimated target times show with "~"
check(lua.eval('BOT_FormatTarget({ time = 62, est = true })') == "~1:02" and lua.eval('BOT_FormatTarget({ time = 62, est = false })') == "1:02", "estimated targets shown as ~1:02")

# ---- Step 2 at 0:00 with the same villagers (HRE 2TC Farms, Papercut): step 1 must still show first ----
lua.execute('BOT_BUILDS = { { civ = "English", name = "Z", steps = { {vil=6,age=1,food=3,wood=0,gold=3,stone=0,time=0,notes={"one"}}, {vil=6,age=1,food=3,wood=0,gold=3,stone=0,time=0,notes={"two"}}, {vil=9,age=1,food=6,wood=0,gold=3,stone=0,time=60,notes={"three"}} } } }')
lua.execute('STATE.race = "english"; STATE.time = 0; STATE.vil = 6; STATE.age = 1; HUMANS = 1; ONESHOTS = {}; _match.options.section_starting_conditions = { option_bot_start_paused = false }; BOT.last = {}; BOTrainer_Start()')
check(lua.eval("BOT.step") == 1, "step 2 at 0:00: match starts on step 1")
lua.execute('STATE.time = 2; BOT_Tick()'); check(lua.eval("BOT.step") == 1, "step 1 stays up for the dwell time")
lua.execute('STATE.time = 5; BOT_Tick()'); check(lua.eval("BOT.step") == 2, "then moves on to step 2")
_ = lua.execute('_match.options.section_starting_conditions = nil')
print("FAILS:", fails)
sys.exit(1 if fails else 0)
