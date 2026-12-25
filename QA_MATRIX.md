# QA matrix — 1.1.3

Local checks in Blender 5.2.2 LTS on Windows, with synthetic images; no commercial artist assets were used.

| Scenario | Outcome |
| --- | --- |
| Height and Normal × PNG, JPEG, TIFF × square, wide, tall | 18 combinations passed; finite, nonflat geometry |
| Density 64, square / 2:1 / 1:2 input | 64×64 / 64×32 / 32×64 grids |
| Rebuild selected target, then Apply for Sculpting | Same object rebuilt; modifier successfully applied |
| DirectX normal convention | Output changed as expected |
| Missing file | Rejected without leaving scene objects |
| Corrupt image | Rejected with a readable error, no division by zero |
| Malformed PNG header with zero dimensions | Invalid dimensions rejected |

22 primary scenarios passed; two additional malformed-input diagnostic checks passed. Actual viewport captures used the supplied height and normal example maps at density 140 (19,600 base vertices), both built successfully. Results are not a guarantee of other platform versions, extreme input sizes or all image encodings.
