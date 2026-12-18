# PGA TOUR 2K23 • Archipelago 0.5.0

An independent local stroke-play season. MyCAREER and 2K rankings are unused. The AP client needs a connection
to your Archipelago room. Use manual scoring or the optional local Windows profile reader. The reader never
writes to your game. See [leaderboards and commands](Leaderboards.txt).

## Joining someone else's multiworld

1. Use [Players/Golfer.yaml](Players/Golfer.yaml) for the Golfer slot. Send the generator that YAML and
   pga2k23.apworld. Use one YAML per slot.
2. Both the generator and player install the same world using Launcher > Install APWorld. Restart Launcher with
   one copy installed. Existing 0.3.1 combined-goal rooms can continue.
3. Open PGA TOUR 2K23 Client. Connect to the host's address and port with slot Golfer and the room password if
   required. Do not host a separate room.
4. Select local stroke play. Use the suggested course on the card, or agree on a local substitute if
   unavailable. Use holes 1–9 for front_nine and holes 1–18 for full_round. Start a fresh round when the round
   counter advances.
5. For automatic scoring type /watch at the first tee and verify the profile and course before typing /auto.
   Repeat each round. Use /unwatch to stop. If entering manually, enter each hole's score relative to par, then
   click Record score. On a par 4, three strokes is -1, four is 0, five is 1. Never enter your running total.
   Wait until the next hole appears. Entries are final.
6. The Tournament and FedEx Cup tabs show live scores and standings. Schedule shows courses and cumulative pass
   requirements. Commands include /card, /schedule, /score -1, /received and /finish.
7. Click Submit victory when the goal is won. Confirm the server announcement. Rejoin the same room and slot to
   resume. Wait for Saving to clear before exiting. Use one active client per slot. Score history is stored as
   shared Archipelago room data and depends on the host retaining the room save.

### Reconnecting and offline holes

Reconnect to the same room and slot. Check /card first. Use /watch or /watch 1234 with your profile suffix.
If the saved course and earlier scores match, compare the proposed holes with your current round.
Only type /catchup if every proposed hole belongs to that round. Old rounds can have the same course and scores.
The client rereads the card before submission. Run /watch again before /auto. For substitutes or missing saves,
enter outstanding holes manually. If a save times out, reconnect and verify the next hole before retrying.
One client per slot is essential because concurrent writes can conflict. Only scores go into room history.
Do not share your profile file. Automatic scoring needs read access to the local Documents folder.

## Rules

These are simplified house rules. Each event gives one check per hole the first time it is played, regardless of
score. Additional rounds and subsequent seasons count toward results only. The first event is open. Each
Progressive Tour Pass grants the next event in order. Passes persist through seasons. Souvenir Golf Balls are
filler. The generator assumes repeat attempts can succeed and requires access to every event. The companion
verifies actual results.

**Complete both** requires the Cup and all four major titles in the same multiworld. Wins persist across
seasons. Winning the Cup first leaves only the missing majors. Winning all majors first leaves the Cup schedule
active. The medium nine-hole schedule has 81 unique checks and eight passes. Extra attempts never duplicate
checks.

**FedEx Cup** starts with you and 11 simulated golfers. Short, medium and full seasons have four, six and eight
regular events respectively, including four majors. First through twelfth earn 500, 300, 190, 135, 110, 100, 90,
85, 80, 75, 70 and 65 points. The top eight advance to FedEx St. Jude. The top five then reach the BMW
Championship. The top three qualify for the TOUR Championship at East Lake. Playoff events award triple points.
The three finalists receive a two, one or zero stroke advantage in points order. Lowest adjusted total wins the
Cup. Missing a cut or losing the finale starts a new season with fresh points. Ties favor the player, then
roster order. Standings show the active field.

**Career Grand Slam** requires a win at the Masters, PGA Championship, U.S. Open and The Open. Wins carry over.
Each new season schedules only the missing titles. No playoff or Cup win is required.

Opponent results are seeded by slot, season and event. Each three holes contributes -1, 0 or +1 with weights 1,
3 and 1. Easy adds one rival stroke per three holes and hard subtracts one. All rounds count toward the
tournament result. Suggested venues are substitutes for the custom schedule.

**Playoff Checks** decides what the FedEx Cup playoff holes may hold. FedEx St. Jude, the BMW Championship and
the TOUR Championship only open after you make each cut, which the generator cannot predict. With the default
filler_only, those holes only receive filler, so other players never wait on your standings. any_item allows
anything there. Career Grand Slam has no playoffs.

**Scoring is on your honor.** Manual entries are not verified against the game. The optional profile reader
checks that the scorecard matches the scheduled course and your earlier holes.

## YAML

- goal = complete_both, win_fedex_cup or career_grand_slam. Pick one before generation.
- season_length = short, medium or full. Ignored for the Slam.
- holes_per_round = front_nine or full_round. Numbers 9 and 18 also work.
- rounds_per_tournament = 1 through 4.
- opponent_difficulty = easy, normal or hard.
- playoff_checks = filler_only or any_item. Ignored for the Slam.

The combined medium schedule with two full rounds has 162 checks and eight passes. The second round affects standings only.

## Development

Use Python 3.13 and the upstream source setup guide. Do not install the packaged world alongside the source
module. From the repository root run python golf/build.py to rebuild the APWorld and python golf/test_season.py
for the standalone tests. Generate with python Generate.py --player_files_path golf/Players --seed 314.

Live tests automatically submit scores. Use disposable rooms only. For a freshly generated solo ZIP run python
MultiServer.py PATH_TO_ZIP --host 127.0.0.1 --port 38361 --disable_save then python golf/smoke.py 38361 --gui in
another terminal. Restart between runs.

python golf/build.py --release ../Release also copies the built APWorld and the sample YAML into the release kit
folder after checking that the built version matches worlds/pga2k23/archipelago.json.

## Support

Report problems on [GitHub Issues](https://github.com/baileyfcross/Archipelago/issues). Include the client log,
your YAML and the room's Archipelago version.

## AI disclosure

The pga2k23-review-fixes changes (the playoff_checks option, region cleanup, release build check, documentation
and tests) were written with Claude, an AI assistant.
