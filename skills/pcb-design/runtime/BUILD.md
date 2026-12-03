# Build the pcb-design runtime image

This recipe builds the local runtime image `localhost/cad-skills-pcb:b7` and the optional 3D model image `localhost/cad-skills-pcb:b7-models`.
It pins the base images by digest, pins `ngspice`, pins `freerouting-cli` 2.6.0 by SHA-256, and pins `kicad-packages3d` in the `models` target.
It installs no SKiDL package and no Python lock file.

## Build

Run from the skill directory:

```bash
podman build --pull=never --tag localhost/cad-skills-pcb:b7 --file runtime/Containerfile runtime
```

To build the optional image with stock KiCad 3D models (for STEP export and render only):

```bash
podman build --pull=never --target models --tag localhost/cad-skills-pcb:b7-models --file runtime/Containerfile runtime
```

`--pull=never` uses only the local base images.
The build needs the network only for `apt-get` and the pinned Freerouting release archive.
If a pinned package version or archive SHA-256 does not match, the build fails.

## After the build

1. Read the local image ID: `podman image inspect localhost/cad-skills-pcb:b7 --format '{{.Id}}'`.
2. Run `pcb.py env --image localhost/cad-skills-pcb:b7`. The report lists the measured versions.
3. Compare the image ID and the versions with `toolchain.lock.json`. Revise the lock by an explicit edit
   of `image`, `digest` and the versions. A rebuilt image has a different ID. Until you revise the lock, `check` exits 2.
4. A revised lock does not certify the `gui` update adapter for the new image. Keep the adapter disabled
   until its own measurement passes (see `SKILL.md`).
5. Keep the `gui` update adapter on `b7`, not on `b7-models`.
