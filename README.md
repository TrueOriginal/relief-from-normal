<p align="center">
  <img src="docs/hero.png" alt="Two relief meshes made from surface maps in Blender" width="100%">
</p>

<h1 align="center">Relief from Normal</h1>
<p align="center"><b>That's a texture. Now it's a mesh.</b><br>A free Blender add-on for turning normal and height maps into relief geometry.</p>
<p align="center">
  <a href="https://github.com/TrueOriginal/relief-from-normal/raw/refs/heads/main/release/relief-from-normal-1.1.3-preview.zip"><b>Download 1.1.3</b></a> |
  <a href="CHANGELOG.md">What's new</a> |
  <a href="QA_MATRIX.md">How it was tested</a> |
  <a href="https://github.com/TrueOriginal/relief-from-normal/issues">Something broke</a>
</p>

English UI · GPL-3.0-or-later

## What does it do?

Take a normal map or a grayscale height map and make some actual geometry out of it. Useful for ornaments, trim details and sculpting. You get a mesh with the same proportions as your image, and you can adjust the density, size, depth and (for normal maps) the broad forms and fine details.

The normal-map part uses Poisson integration with NumPy. The relief lives in a Geometry Nodes modifier, so you can change the depth afterwards or apply it for sculpting. You can also let it update when you save the input image again.

## Make something bumpy

Download the ZIP without unpacking it. In Blender, use **Edit > Preferences > Add-ons > Install from Disk**, choose the ZIP and enable Relief from Normal. Open the **N** sidebar, tab **NormalTool**.

### A height map

1. Download this [little height map](docs/height-input.png).
2. Select **Height**, open the file and set Density to 140, Size to 2.8 m and Depth to 0.22 m.
3. Press **Create Relief**.

![Actual height relief in Blender, 1.1.3](docs/ui-height.png)

![The result from the height map](docs/height.gif)

### A normal map

1. Try this [normal map](docs/normal-input.png) instead.
2. Select **Normal** and open the file. Use the same settings to compare. Turn on **DirectX (Flip Green)** only if your map uses that convention.
3. Create or rebuild the relief. Play with **Refine** if it needs work. Want to sculpt it? **Apply for Sculpting**.

![Actual normal-map relief in Blender, 1.1.3](docs/ui-normal.png)

![The result from the normal map](docs/normal.gif)

The two GIFs were made with 1.1.2 in Blender 5.2.2. The camera moves around the actual result, and both base meshes have 19,600 vertices. The input files are right here so you can try them. The screenshots are from 1.1.3.

## Questions

**Will I get the original high-poly mesh back?**

No, sorry. Normals don't remember the original absolute height or geometry you can't see. The add-on reconstructs an approximation, which you can edit.

**Can I make it really dense?**

Yes. Your computer may have opinions. Start small and add resolution when you need it.

**Do I need internet, an API key or another model?**

No. It works with your local image. New node groups have the English **Depth** input; existing node groups with the old socket name still work.

## What has actually been checked?

Blender 5.2.2 LTS on Windows. The current ZIP installs, enables and disables. Normal and height maps, PNG, JPG, TIFF, square and rectangular images: 18 combinations. Rebuilding and applying the result, flipping the normal convention, missing and corrupt files: all included in the 22 primary checks. See [QA matrix](QA_MATRIX.md) and [smoke tests](SMOKE_TEST.md). The code declares Blender 4.2+, but other Blender versions and operating systems have not been independently checked here.

## About

Another little tool I made for my own work as a 3D artist, with AI-assisted coding. If it saves you some time, lovely. If it doesn't, [let me know why](https://github.com/TrueOriginal/relief-from-normal/issues). Include your Blender version, OS, map type and a reproducible example without confidential assets.

Free and open source under [GPL-3.0-or-later](LICENSE).
