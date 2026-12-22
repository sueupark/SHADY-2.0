# Phase 8 · supervised single-actuator bench

**Uncommissioned. Keep the motor supply disconnected.** No wiring, limit switches, sensor readings, stroke, travel per pulse or stopping distance have been verified on a physical unit. No canopy or human load is needed. Use a secured, unloaded actuator with its entire travel guarded. This software is experimental and cannot replace an independent power cutoff.

## What runs where

The board initiates Wi-Fi HTTP POSTs to a separate FastAPI service on port 8766. It sends VEML7700 lux, BME280 temperature and relative humidity, radar state, contact states and a physical request. The service loads a snapshot of the trusted local forest at startup. It uses operator-observed pedestrian count and number of occupied lateral bands from the bench settings. These are static inputs for a supervised trial. Recheck them before each trial and restart the service after changes. Keep observers outside the travel area. Neither camera replay nor browser sliders control hardware.

The server signs one reply bound to the authenticated sample. A unique nonce prevents duplicate acceptance. Both sides use HMAC-SHA256 with the same ASCII key. HTTP leaves measurements visible. Use a dedicated isolated private network with the host firewall allowing only the board, never public port forwarding. Do not share local files, compiled images, or serial traces. The simulator remains on localhost port 8765.

## Sensor-only checkout

1. Identify the exact ESP32-S3 board and module, pinout, memory variant, breakouts, driver and actuator. The PlatformIO compile target is an ESP32-S3 DevKitC-1 N8. Change it if needed. Confirm signal levels, supply requirements, common reference or isolation, and GPIO availability against those exact schematics. Avoid flash, PSRAM, USB, strapping and reserved pins. See [Espressif GPIO guidance](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/gpio.html).
2. On a fresh checkout run `.venv/bin/python scripts/setup_bench.py` once. Local files already exist on this Mac. Keep the two generated keys identical. Fill in firmware/include/local.h privately with Wi-Fi details and the server URL, for example `http://192.168.1.20:8766/v1/poll` using the computer's actual private IP. Keep VERIFIED false and both backend verification flags false.
3. With power isolated, verify the shared I²C bus for SDA_PIN and SCL_PIN, pull-ups to compatible logic voltage and addresses (VEML7700 0x10, BME280 0x76 or 0x77). Assign RADAR_RX for LD2410C TX and reserve a distinct unused RADAR_TX GPIO. Leave the transmit wire disconnected. Verify compatible levels before connection. Expect [normal UART reports](https://github.com/ncmreynolds/ld2410/blob/main/docs/HLK-LD2410C_protocol.md) at 256000 baud. Keep the motor driver disconnected throughout this stage.
4. From the project root run `make bench-test`, `make firmware-build` and `make bench-server BENCH_IP=192.168.1.20` with the actual host address. After confirming board identity, flash the sensor-only build through PlatformIO to the identified USB port. Use the serial monitor at 115200. Missing settings or initialization faults leave the board disabled.
5. Inspect readings with the following query. Compare lux, °C and %RH with references. Test radar coverage, presence, missing reports, sensor unplug, reboot and loss of Wi-Fi. An invalid radar report blocks motion. An environmental read failure can suppress the entire sample. Monitor-only home/end fields are placeholders. Stop the service when testing ends.

```sh
sqlite3 -header -column logs/bench.sqlite 'SELECT received_utc, sample, demand, issued, reason FROM readings ORDER BY rowid DESC LIMIT 5;'
```

The log records server receipt and issued permissions. A row cannot prove board execution, live freshness at query time, or actuator displacement. Keep test clients away from this database. Automated tests use temporary databases.

## Required checks before any powered movement

The following are required interfaces to verify or add. They are not documented as present on the available parts. Have a qualified person check the circuit and test with motor power isolated. Record the exact parts, wiring, measured values and evidence in a private commissioning record.

| Signal | Expected behavior to verify |
| --- | --- |
| PERMIT | Active-low auxiliary contact on an independent emergency-stop and hold-to-run power chain. Opening it must physically remove drive power even with a stuck controller. |
| HOME_NC / HOME_NO | Complementary contacts to logic ground. At home only HOME_NO is closed. Away only HOME_NC is closed. Neither or both closed blocks motion. |
| FAR_NC | Normally closed to logic ground, opens at full extension. Verify independent directional hard limits at both ends that work without firmware. |
| AUTO_BUTTON / OUT_BUTTON / BACK_BUTTON | Separate normally open momentary contacts to logic ground. Verify release, conflicting inputs, open circuits and held-at-boot behavior. |
| R_EN / L_EN / RPWM / LPWM | Confirm driver interface, polarity, direction and voltage compatibility against the actual module. Expect active-high enables, RPWM outward and LPWM inward. Verify external default-off bias during reset, boot and power loss. The [Infineon chip sheet](https://www.infineon.com/dgdl/Infineon-BTS7960-DS-v01_01-en.pdf?fileId=db3a304412b407950112b43945006d5d) alone does not validate a carrier board. |

- Check rated voltage, stall current, wire and fuse sizing, driver thermal limits, isolation, polarity, strain relief, physical guarding, travel clearance, independent stops and an accessible hard disconnect. A radar module is not a safety-rated protective device.
- Verify actuator documentation, measured usable stroke, limit continuity and actual home reference without powered motion. Establish a conservative maximum jog travel including shutdown lag and coast from validated specifications or independent fixture evidence. If any evidence is missing, leave motion disabled. An 80 ms software timer is not a guaranteed physical stopping bound.
- After wiring and limits are verified, use a logic probe with motor power still isolated. Assign verified GPIOs and set firmware VERIFIED true only for this checked fixture. Enter the measured stroke_mm and conservative jog_bound_mm in config/bench.local.json. Set wiring_verified and limits_verified true only with evidence. Rebuild, flash and restart. Test the complete enable and direction waveform, independent cutoff, button release, both limits, stale replies, sensor faults, Wi-Fi loss and reset. Stop if any test fails. Do not infer direction from wire colors.
- Only after independent sign-off, perform a supervised unloaded jog with the travel area clear and disconnect accessible. Check direction, stopping and limits before further tests. Restore disabled settings and isolate power afterward.

## Minimal demonstration

With a healthy sample, permit and released buttons, one new physical press can request one pulse. Hold through the exchange. Release all buttons before another request. AUTO requests outward motion only from verified home, with a nonempty observed scene, model demand at least 50 and tree-agreement score at least 0.7. That score is a heuristic. OUT overrides demand from home. BACK requests retraction when away from home. Presence or invalid sensors inhibit both directions. There is no automatic homing.

An HTTP exchange occurs only with motor outputs off. A fresh post-reply clear radar report and unchanged controls are required. The board rejects an expired 350 ms request, targets at most 80 ms of drive via a local loop and separate software timer, and monitors contacts, radar and Wi-Fi during that pulse. Network loss cannot renew it. A server outage during a pulse may only be apparent after that pulse ends. Software timing is subject to scheduling and hardware faults.

**Demand is a model preference on a 0–100 scale. Physical position is unknown between limits.** No timing-to-distance conversion, intermediate target tracking or closed-loop position accuracy is claimed.
