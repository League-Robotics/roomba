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
- Tag family 36h11 replaced by 25h9: `firmware/third_party/apriltag/tag25h9.*`
  from openmv/apriltag `636b9ba`, `common/config.h`, `services/apriltag_decoder.c`,
  `apps/apriltag/apriltag_config.h` (35 ids). Built, never flashed.

## Known before the first flash

- The detector takes at most 65,535 pixels, so 320 x 240 needs
  `APRILTAG_ENABLE_32BIT_UNIONFIND` and more memory; it runs on 160 x 120 now.
- On the Mac the same detector code read generated 25h9 tags down to about
  11 px across at full detail, about 20 px with the firmware's decimate 2.
- A mirrored picture does not decode.
- Stock firmware to go back to: github.com/HuskyLens/HUSKYLENSUploader
  (`HUSKYLENSWithModelV0.5.1bNorm.kfpkg`, `kflash.py`). Not tried.
