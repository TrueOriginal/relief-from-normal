<p align="center">
  <img src="docs/hero.png" alt="Relief from Normal: two actual Blender outputs reconstructed from surface maps" width="100%">
</p>

<h1 align="center">Relief from Normal</h1>
<p align="center"><b>Give your surface maps actual depth.</b><br>A free Blender add-on for reconstructing editable 3D relief from normal or height maps.</p>
<p align="center">
  <a href="https://github.com/TrueOriginal/relief-from-normal/raw/refs/heads/main/release/relief-from-normal-1.1.2-preview.zip"><b>Download v1.1.2 ZIP</b></a> &nbsp;·&nbsp;
  <a href="CHANGELOG.md">Changelog</a> &nbsp;·&nbsp;
  <a href="SMOKE_TEST.md">Test results</a> &nbsp;·&nbsp;
  <a href="https://github.com/TrueOriginal/relief-from-normal/issues">Report an issue</a>
</p>
<p align="center">Blender &nbsp; | &nbsp; GPL-3.0-or-later &nbsp; | &nbsp; English UI &nbsp; | &nbsp; Local processing</p>

## Turn a texture into geometry

A quick way to create a mesh for ornaments, sculpting, trim details and game-art experiments. Accepts a normal map or a grayscale height map, then creates a relief mesh with adjustable proportions and depth.

### Grayscale height input

![A synthetic height map converted into a rosette relief in Blender](docs/height.gif)

[Try the example height map](docs/height-input.png).

### Normal-map reconstruction

![An analytic normal map converted into an editable relief mesh in Blender](docs/normal.gif)

[Try the example normal map](docs/normal-input.png).

Both examples were generated using v1.1.2 in Blender 5.2.2, with synthetic input maps created for these demonstrations. The GIFs rotate the camera around the actual mesh output.

## Features

| Capability | What it does |
| --- | --- |
| Two input types | Normal maps or grayscale height maps |
| Normal integration | Poisson reconstruction of surface height using NumPy |
| Adjustable geometry | Set mesh density, size, depth, details and broad forms |
| Non-destructive workflow | Edit the Geometry Nodes displacement, or apply it for sculpting |
| Optional local updates | Refresh when a chosen input image is saved again |
| Depth compatibility | English Depth input on new groups, previous socket names still supported |

Normal-map reconstruction is an approximation: the original absolute height and hidden geometry cannot generally be recovered from surface normals alone.

## Quick start

1. Download the [installable ZIP](https://github.com/TrueOriginal/relief-from-normal/raw/refs/heads/main/release/relief-from-normal-1.1.2-preview.zip). Do not unzip it.
2. Open **Edit → Preferences → Add-ons → Install from Disk**, choose the ZIP and enable Relief from Normal.
3. Open the **N sidebar → NormalTool**. Select a local input map and choose **Normal** or **Height**.
4. Start with a low density, adjust the depth and choose **Create Relief**.
5. Keep the modifier editable or apply the output when you are ready to sculpt.

Large mesh densities can be expensive in memory and processing time. Start small and increase only as needed.

## Compatibility and status

- Current preview: **1.1.2**, English interface.
- Code declares Blender 4.2 or newer. Tested on **Blender 5.2.2 LTS on Windows**, including isolated ZIP installation, enable/disable, height input, generated normal input and depth-socket compatibility.
- Other Blender releases and operating systems are not yet independently verified.
- No cloud service, API key or separate model is needed. The add-on processes the selected local image.

Developed under the direction of a 3D artist using AI-assisted coding. See [the documented smoke tests](SMOKE_TEST.md) for what has actually been checked.

## Feedback & contribution

Try it on a non-confidential example and open an [issue](https://github.com/TrueOriginal/relief-from-normal/issues) if something is missing or breaks. Include Blender version, operating system, map type and reproducible steps.

The source is available under **GPL-3.0-or-later**. See [LICENSE](LICENSE).
