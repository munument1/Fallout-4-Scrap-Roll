# Scrap Roll · Collector

**Fallout 4 development checkpoint · GPL-3.0-only · No playable release**

This branch is the campaign scavenging prototype. Equip the Scrap Roll weapon and one big orange ball rolls along with the player, moved by an F4SE plugin. [Measured in the game on 1.11.240](docs/FOLLOW.md). **The same DLL targets 1.10.984 and 1.10.163, both untested.** Loose junk and items stick to the ball when it touches them, and loot boxes give up their contents while the box stays. Hold the reload key or unequip the ball, and it asks whether to launch everything into the sky, with a cutscene, for the caps a trader would pay, or to keep it in the inventory. In a settlement of your own it goes into the workshop instead. Five ball skins are made for caps at the weapons workbench. Dead enemies of every size stick to the ball too, and come down on one heap or go up with the rest. Living enemies lose what they carry. Traffic cones, carts and cars stick and turn into scrap, and in a settlement of your own so does the old rubble, but nothing you built. Thirteen switches decide what the ball takes, with an MCM page that has not been tried with MCM installed.

[다음 작업 지시서 · 복사용](docs/NEXT_TASK.ko.md) · [작업 지침](AGENTS.md) · [한국어 개발 인계](docs/HANDOFF.ko.md) · [Work log](WORKLOG.md) · [Build & verify](docs/BUILD.md) · [Source map](docs/SOURCE.md) · [License](LICENSE.txt)

![Melee controller and Star Token of an earlier design, no longer in the mod](docs/gear.png)

## Resume on another PC

Use a short, writable path outside the game or your mod manager. A shallow clone downloads just this branch's current files. These commands build and verify the original assets without launching Fallout 4.

```powershell
git clone --depth 1 --single-branch --branch wip/collector https://github.com/munument1/Fallout-4-Scrap-Roll.git ScrapRoll-Collector
Set-Location ScrapRoll-Collector
py -3.14 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python -B -X utf8 collector/check.py --reference
& $python -B -X utf8 test/collect/lightbox.py
Start-Process ".\build\collect\lightbox.html"
```

For the **diagnostic ESP and both BA2 archives**, configure the game, F4SE scripts and Caprica in [Build & verify](docs/BUILD.md). The command is `& $python -B -X utf8 collector/check.py --probe --reference`. Do not put this experiment in an ongoing campaign. It uses two test balls to compare different attachment methods.

## Where this is going

- Equip **Scrap Roll** in the Weapons tab to call up a character-sized rolling ball and the party hat. Switch weapons to dismiss them and recover prior headgear. Keep normal movement, combat and the player's size.
- Collect eligible loose items, container contents and ordinary defeated enemies. Locked containers are off by default. Living enemies are robbed, never carried. Exclude companions, quest targets and important NPCs.
- Empty cargo into the inventory, or into the workshop in a settlement of your own, or launch it and be paid what a trader would pay. Ball skins are made at the weapons workbench for caps. The ball has one size. Keep the HUD and controls in English and read item names from the installed game language.

![Selected frames from the original Star Keeper offering animation](docs/sky.png)

The illustration above comes from the independent vector timeline. The local lightbox replays the original vector frames without Flash or a game install.

## Other versions

The [previous arcade checkpoint](https://github.com/munument1/Fallout-4-Scrap-Roll/tree/wip/2026-12-31-mouse-hud-castle) retains the region boards, soundtrack, timed modes and old scripts. The [main branch](https://github.com/munument1/Fallout-4-Scrap-Roll/tree/main) holds the earlier arcade project. Use a separate checkout for each. The Collector build needs neither of them.
