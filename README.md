# print-cards

A small GTK PDF printer for dimensionally exact work — card sheets, templates,
calibration gauges, anything where 100% must mean 100%.

It exists because on a driverless (IPP Everywhere) CUPS queue, "original size"
in a normal viewer does **not** print at original size. This tool always sends
`-o print-scaling=none` to `lp`, and reports the job's attributes back from
CUPS after printing, so a bad job is caught in seconds — not by ruler.

## The problem

On IPP Everywhere queues (e.g. HP Color LaserJet Pro M478f-9f via
`ipps://…:631/ipp/print`), the generated PPD exposes no scaling option and the
printer reports `print-scaling-supported: auto, auto-fit, fill, fit, none`
with **no default**. Viewers such as Okular map "original size" to *no scaling
attribute at all*, so the CUPS/libcupsfilters default (`auto` → fit into the
printable area) shrinks every full-bleed sheet by ~4% — a 50 mm gauge prints
as 48 mm. The PDF is correct; the job is underspecified.

The fix is one attribute: `lp -o print-scaling=none`. `print-cards` makes
that impossible to forget.

## Features

- File picker with preflight: refuses to print if any page being printed is not
  US Letter (792×612 pt)
- Granular, independent controls — no presets that silently lock options:
  - **Printer:** any CUPS or driverless network printer; starts on the last one
    used, or your system default the first time
  - **Pages:** all / odd (fronts) / even (backs) / custom range (`1-4, 7, 9-12`)
  - **Sides:** one-sided / duplex long edge / duplex short edge
  - **Paper:** tray (Tray1 / Tray2 / Auto), media type (Cardstock / Stationery / Auto)
  - **Output:** quality, colour, copies
- Always `media=Letter -o print-scaling=none`
- Jobs queue back to back: send odd pages, then even, without waiting; each
  job has its own live status line and a **Cancel** button
- Reports how many sheets each job uses, so when hand-feeding you know when the
  fronts are finished and the backs begin
- After one-sided odd pages are sent, switches to even pages, ready to queue the
  backs straight away
- Remembers the last-used printer, folder, pages, sides, tray, media type, quality and
  colour in `~/.config/print-cards/settings.json`. Copies always start at 1, and
  it never reopens on even pages or a custom range
- Asks before sending the same file and pages twice in a row
- Post-job verification: polls CUPS and shows the retained job attributes
  (`print-scaling`, `page-set`, `InputSlot`, `MediaType`, …)
- `--dry-run` mode prints the exact `lp` command without sending anything

## Requirements

- Linux with CUPS (`lp`, `lpstat`)
- Python 3 with GTK 3 bindings (`python-gobject`) and pycups
- `pdfinfo` (poppler-utils) for preflight — optional; the tool still prints without it
- Dependencies:
  - Arch: `sudo pacman -S python-gobject python-cups poppler`
  - Debian/Ubuntu: `sudo apt install python3-gi python3-cups poppler-utils`
- A CUPS queue whose `InputSlot` values include `Tray1`/`Tray2` (the HP
  M478f-9f naming used here) — other printers may name trays differently;
  use **Auto** or pass your queue's values via the GUI, and check with
  `lpoptions -p <queue> -l`.

## Install

```bash
git clone https://github.com/drewgrgich/print-cards.git
cd print-cards
cp print-cards ~/.local/bin/
chmod +x ~/.local/bin/print-cards
cp print-cards.desktop ~/.local/share/applications/
update-desktop-database ~/.local/share/applications 2>/dev/null || true
```

Make sure `~/.local/bin` is on your `PATH` (it is on most desktop setups).
Verify without printing:

```bash
print-cards --dry-run sheet.pdf --odd --tray1 --cardstock
# should print: lp -d <queue> -o media=Letter -o print-scaling=none ...
```

## Open With…

The included `print-cards.desktop` registers the app for `application/pdf`
(and `application/x-pdf`), so it appears in the file manager's **Open With…**
menu. The default PDF viewer is left unchanged — `print-cards` is an
additional choice, not a replacement viewer. Verify with:

```bash
gio mime application/pdf   # print-cards.desktop should be listed
```

## Use

```bash
print-cards                 # GUI
print-cards sheet.pdf       # GUI, pre-loaded
print-cards --dry-run sheet.pdf --odd --tray1 --cardstock
```

Configuration is by environment variable:

| Variable | Meaning |
|---|---|
| `PRINT_CARDS_PRINTER` | Printer to start on, overriding the remembered one (`SILHOUETTE_PRINTER` also works) |
| `PRINT_CARDS_DIR` | Initial folder for the file picker (overrides the remembered folder) |

## Alternative: fix the queue default instead

If you only need viewers to behave, set the queue default once (needs sudo):

```bash
sudo lpadmin -p <queue> -o print-scaling-default=none
```

That keeps PDF pass-through and makes Okular/Firefox print true too. The
`print-cards` tool remains useful for odd/even, tray, and media-type control
in one place. (Note: `lpadmin` defaults are per-queue; `lpoptions -d <queue>
-o print-scaling=none` is the per-user equivalent.)

## Verification

Print a sheet with a known gauge (a 50 mm bar) and measure it. Development
verification on an HP Color LaserJet Pro M478f-9f: plain proof and
`--odd --tray1 --cardstock` both measured **50 mm**; the same file from
Okular measured 48 mm. Job attributes confirmed `print-scaling=none` in
both cases.

## Prior art

The underlying bug and fix are well documented — this repo is a small,
standalone GUI around them, not a new mechanism:

- **PdfCraft** (`storytold/pdfcraft`, issue #7207) hit the identical 97%
  shrink; its fix in `craft-libs` now sends `print-scaling=none` for actual
  size. A full app, not a general print utility.
- **label-printer-mcp** — the closest analogue: a dedicated 4×6 label
  printer (CLI/library/MCP) that crops losslessly and passes
  `print-scaling=none`. Labels only, no GUI.
- **LeatherCAD ADR 0019** diagnosed the same Okular behaviour (96% from
  both scale modes) and built printing into the app itself.
- **cups-web** and **cups-mcp** are generic CUPS front-ends that pass
  `print-scaling` through; neither is a print-at-true-size tool.
- Many apps now embed the flag internally (ImageGlass, OpenCADStudio,
  Darkline, kitab, OfficeIMO) — which is why the problem persists only in
  viewers that leave it to the queue default.

What was missing, as far as we found: a standalone, GUI, Open-With-able
printer for arbitrary PDFs with odd/even, tray, and media-type control that
*always* sends `print-scaling=none` and verifies the job afterwards.

## License

MIT — see [LICENSE](LICENSE).
