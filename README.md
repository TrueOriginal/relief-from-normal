# Relief from Normal

A Blender add-on that turns a normal map or height map into editable 3D relief geometry, intended for ornaments, sculpting and game art.

## Features
- Integrates normal-map slopes with a Poisson solver using NumPy; accepts grayscale height maps.
- Controls for detail, broad forms, depth and mesh density.
- Editable Geometry Nodes displacement with an apply option for sculpting.
- Optional monitoring of the chosen local input image for interactive updates.

## Install
The code declares Blender 4.2 or newer. Download the [installable preview ZIP](release/relief-from-normal-1.1.2-preview.zip), choose Edit > Preferences > Add-ons > Install from Disk and enable Relief from Normal. In the 3D View, open the N sidebar > NormalTool. Choose a local image, select normal or height input, then create the relief. Start with low mesh density.

English interface, tooltips and feedback. The input field is empty by default; no personal paths or sample artwork are bundled. Actual Blender-version compatibility should be checked per release.

## Support
Report Blender version, OS, map type and a minimal non-confidential example when reporting issues.

## License
GPL-3.0-or-later; see LICENSE. Independent from the original tool bundle.

