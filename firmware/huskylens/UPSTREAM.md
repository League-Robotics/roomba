# Where this came from

A plain copy (no submodule, no history) of
[aztechell/hackylens](https://github.com/aztechell/hackylens), open firmware for
the DFRobot HuskyLens (SEN0305, Kendryte K210). MIT licence, see `LICENSE`;
third-party licences are under `firmware/third_party/`.

- Commit `0a5d881da35cf57b042e48b8d2aa5624a2743f74` (2026-12-07), one commit after `v1.0.0`.
- Copied 2026-12-17 with `git archive`.

It is ours to cut down (Eric, 2026-12-17): the lens becomes minotaur's
upward camera and only has to report where 25h9 tags are. We do not plan to
merge upstream changes.

## Changed since the copy

- `build.sh`, `docker/Dockerfile`: build on a Mac in Docker (upstream builds on
  Windows only). `./build.sh` writes `dist/hackylens-full-huskylens-sen0305.bin`.
- **25h9 instead of 36h11:** `firmware/third_party/apriltag/tag25h9.*` from
  openmv/apriltag `636b9ba`, `common/config.h`, `services/apriltag_decoder.c`,
  `apps/apriltag/apriltag_config.h` (35 ids).
- **The whole 320 x 240 picture is scanned** (`APRILTAG_INPUT_W/H`, 32-bit
  union-find), quads searched at two-thirds resolution (`APRILTAG_QUAD_DECIMATE 1.5`):
  about 290 ms a scan. Full resolution (1.0) crashed core 1 on its first scan
  ("core dump: fault store"), taken to be out of memory, and is now used only
  on windows of 160 x 120 or less. Half resolution (2.0, 130 ms) missed tags of
  16 to 23 px about every other try, which is the size of a ceiling tag from the floor.
- **Corners over the cable:** request `0x04 GET_TAGS`, reply `0x84`:
  `scan:u32 count:u8 units:u8 width:u16 height:u16`, then per tag (at most 6)
  `id:u16 hamming:u8 0:u8 confidence:u16` and four `x:i16 y:i16` corners in
  1/units pixel (units = 32), in the detector's order. `services/tag_corners.*`,
  `external_link_service.c`, `apriltag_controller.c`, `corners_q5` in
  `apriltag_decoder.*`. The Pi side is `tools/eyes_server.py`.
- **Starts in APRILTAG** when no autostart is chosen (`autostart_controller.c`);
  hold BACK at power-on for the menu.
- Three `[BOOT]` progress lines around the storage mounts (`firmware_startup.c`).

## Flashing

Through the lens's own USB port, from a computer it is plugged straight into:

    uv run --with pyserial python tools/hkflash.py flash dist/hackylens-full-huskylens-sen0305.bin \
        --board huskylens-sen0305 --port /dev/cu.usbserial-XXXX

On the Mac this works. Behind three USB hubs on buzzkill (2026-12-17) the lens
stopped at its boot logo and flashing lost contact after the loader; cause not
proven, power is the guess. The robot cable (Gravity port) cannot flash.

## Known

- `apriltag_result_t.corners` (float) read back as zero on core 0, so upstream's
  distance readout is probably wrong too; we use `corners_q5`.
- On the Mac the same detector read generated 25h9 tags down to about 11 px
  across at full detail, 13 px at 1.5 and, unreliably, 20 px at 2. A mirrored picture
  does not decode.
- First boot logs `lfs.c: Corrupted dir pair`: the user-file area was never formatted.
- Stock firmware to go back to: github.com/HuskyLens/HUSKYLENSUploader
  (`HUSKYLENSWithModelV0.5.1bNorm.kfpkg`, `kflash.py`). Not tried.
- Upstream's own tests and docs still describe 36h11 and 160 x 120; not updated.
