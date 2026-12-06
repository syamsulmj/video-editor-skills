# Test fixtures

The word lists are small, hand-written phrases. The smoke test makes a temporary landscape test clip, attaches a hand-written transcript and runs the real editor. It removes the work files on exit.

Enable media tests in an environment with FFmpeg, ffprobe, Pillow, OpenCV and the installed editor render assets. Set `VE_RUN_RENDER_TESTS=1`. On the shared development machine, run that test process under the heavy lock. `VE_DOC_IMAGES=1` also saves README stills.
