# PGA TOUR 2K23 • 0.2.0

Manual companion for Archipelago 0.6.8 and the tested upstream commit afedf4e9. No game modifications. The player reports each completed hole. Courses are locked in the companion only. Any score counts.

## Play the included seed

1. Install Archipelago 0.6.8 from https://github.com/ArchipelagoMW/Archipelago/releases/tag/0.6.8 with the generator and server. Extract the outer play kit. Leave the AP_*.zip inside intact.
2. In Archipelago Launcher use Install APWorld and select pga2k23.apworld. Restart Launcher. Keep just one copy of this world installed.
3. Choose Host and open AP_21683821963091885080.zip. Keep the server window open. Check the displayed port. On a default setup it is 38281.
4. Choose PGA TOUR 2K23 Client in Launcher. Connect to 127.0.0.1:38281 and enter Golfer when prompted. Use the server's actual port if different.
5. Play holes 1 through 9 at TPC Deere Run in local stroke play. Press Report once after completing each hole. The button advances when the server acknowledges it. Reports are permanent for this save. To test without playing, use a separate copy of the seed in a new folder.
6. After nine holes and one Progressive Tour Pass, play TPC Scottsdale. After eighteen holes and two passes, play TPC Sawgrass. Both passes may arrive early. Souvenir Golf Balls are filler. After the last hole press Submit victory and check for the goal announcement.
7. Reconnect to the same room and slot to resume. Commands include /card, /received, /hole 1 1 and /finish. In a multiworld, other players may hold your passes.

## Generate another seed

Install the world on the generator and golfer's client. Place Golfer.yaml in the generator's Players directory along with any other players' YAML files. Use unique slot names and select Generate. Host the new ZIP. The client connects with the slot name in the YAML. The bundled seed is solo.

## Source development

Use the source project OR the installed APWorld in a given installation. Do not load both. From the source root use Python 3.13, follow docs/running from source.md, then run the following in separate terminals as needed.

    python ModuleUpdate.py
    python golf/build.py
    python Generate.py --player_files_path golf/Players --seed 723
    python Launcher.py

The build script creates pga2k23.apworld at the repository root. Source Launcher discovers worlds/pga2k23 directly. For a disposable live test start the following server and then run the test in another terminal. It automatically sends all 27 checks. Only use it on the fresh test seed.

    python MultiServer.py output/AP_21683821963091885080.zip --host 127.0.0.1 --port 38351 --disable_save
    python golf/smoke.py --gui

The test verifies Launcher registration, invalid reports, item receipts, every check and goal submission. Verify the server announces completion. Omit --gui to test commands instead. Restart the disposable server between tests. The logic assumes every available hole can be finished without additional equipment. The generator models victory as access to the finale. The client requires all checks for victory. IDs are provisional for private rooms.
