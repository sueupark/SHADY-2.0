# ESP32-S3 prototype

The prototype measures light, temperature and humidity and receives radar data. Two PlatformIO builds separate sensor testing from actuator control. Neither build takes commands from the dashboard.

**Keep motor power disconnected during sensor tests.** Sensor readings alone cannot verify actuator travel, stopping distance or clearance.

## Sensor test

The standalone [sensor test](src/sensor_test.cpp) reads the VEML7700 and BME280 and counts incoming radar bytes. A byte count confirms communication only. It does not establish whether the path is clear.

With PlatformIO installed, build from the project root.

```sh
cd firmware
pio run -c sensor_test.ini
```

Check the board and pin assignments before flashing. The serial monitor runs at 115200 baud.

## Bench controller

The [controller](src/main.cpp) sends sensor readings, switch states and button requests to a local service on port 8766. The service combines these readings with the operator’s pedestrian count and occupied zones. Restart it after changing those settings.

Use an isolated private network. The board and server authenticate messages with a shared key, but HTTP leaves readings visible. Keep credentials and compiled firmware private.

From the project root, run `.venv/bin/python scripts/setup_bench.py` once on a fresh checkout. Configure Wi-Fi and the server address in `firmware/include/local.h`. Leave all verification flags false during sensor testing.

- `make bench-test` checks the interlocks and server logic.
- `make firmware-build` builds the controller.
- `make bench-server BENCH_IP=<host-ip>` starts the service. Replace `<host-ip>` with the computer’s private IP address.

The service logs requests and permissions in `logs/bench.sqlite`. A logged permission does not confirm physical movement.

## Required checks before any powered movement

Verify each interface on the physical fixture. Keep the actuator secured, unloaded and guarded, with an independent power cutoff. Have a qualified person check the circuit and test with motor power isolated. Record the exact parts, wiring, measured values and evidence in a private commissioning record.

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

## How the controller handles a request

With a healthy sample, permit and released buttons, one new physical press can request one pulse. Hold through the exchange. Release all buttons before another request. AUTO requests outward motion only from verified home, with a nonempty observed scene, model demand at least 50 and tree-agreement score at least 0.7. That score is a heuristic. OUT overrides demand from home. BACK requests retraction when away from home. Presence or invalid sensors inhibit both directions. There is no automatic homing.

An HTTP exchange occurs only with motor outputs off. A fresh post-reply clear radar report and unchanged controls are required. The board rejects an expired 350 ms request, targets at most 80 ms of drive via a local loop and separate software timer, and monitors contacts, radar and Wi-Fi during that pulse. Network loss cannot renew it. A server outage during a pulse may only be apparent after that pulse ends. Software timing is subject to scheduling and hardware faults.

**Demand is a model preference on a 0–100 scale. Physical position is unknown between limits.** No timing-to-distance conversion, intermediate target tracking or closed-loop position accuracy is claimed.
