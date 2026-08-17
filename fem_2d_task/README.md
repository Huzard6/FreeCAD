# FreeCAD 2D FEM CalculiX task package

This directory archives the implementation notes, automated scripts, reports,
and solved FreeCAD examples produced while adding 2D CalculiX support for
Pressure, Heat Flux, Contact, Tie, and Body Heat Source constraints.

## Contents

- `docs/` — architecture, implementation, decisions, progress, and execution reports.
- `scripts/` — FreeCADCmd end-to-end and diagnostic scripts.
- `reports/` — JSON output captured from the automated runs.
- `examples/` — five solved `.FCStd` documents, their manifest, and viewing instructions.
- `DEFECTS.md` — known defects, validation gaps, and recommended priorities.

## Verified results

- 2D Pressure: solved; maximum displacement about `0.000473837 mm`.
- 2D Heat Flux (DFlux): solved; temperature range `300–301.667 K`.
- 2D Contact: solved; finite displacement/stress and separated contact surfaces.
- 2D Body Heat Source (Dissipation Rate): solved; maximum temperature `365.881 K`.
- 3D Pressure regression: solved with no observed regression.

## Known limitation

The FreeCAD-side 2D Tie mapping and CalculiX input generation are implemented,
but the nonconforming CPS/CPE Tie case does not produce a trustworthy physical
solution with CalculiX 2.22. See `DEFECTS.md` and the Tie JSON report. It must
not be reported as a successful solver validation.

The scripts and reports preserve the original Windows validation environment;
some diagnostic scripts contain absolute paths and may need adjustment after a
fresh clone.
