# print-cards

**PDFs printing slightly too small on Linux?** print-cards prints them at
exactly 100%, every time.

It is for anything that has to come out the right size: game cards, sewing
patterns, labels, woodworking templates, calibration sheets. It also makes
hand-fed double-sided printing easier.

![print-cards window after sending fronts and backs](docs/screenshot.png)

## Do you have this problem?

1. Download the test page: [Letter](test-pages/test-page-letter.pdf) or
   [A4](test-pages/test-page-a4.pdf).
2. Print it from your usual PDF viewer at "original size" or "100%".
3. Measure the 50 mm bars.

If they measure about 48 mm, your prints are being shrunk to fit. Print the
same page from print-cards and measure again.

## Features

- **Exact size:** always sends `print-scaling=none`. Won't print a page that
  doesn't match the selected paper (Letter or A4).
- **Hand-fed double-sided printing:** send the odd pages, then the even pages
  straight away. print-cards tells you how many blank sheets to load, and how
  many printed sheets to load after them.
- **Your printer's own options:** trays, media types and quality settings are
  read from the selected printer.
- **Job tracking:** each job shows its sheet count and status, and can be
  canceled. Finished jobs show the settings CUPS recorded.
- **Repeat warning:** asks before sending the same file and pages twice in a row.
- **Remembers your settings**, including tray, media and quality for each
  printer. Copies always start at 1, and it never reopens on even pages or a
  custom range.

## Install

Needs Linux with CUPS, Python 3, GTK 3 and pycups. `pdfinfo` (poppler) is
optional, but without it page sizes and sheet counts can't be checked.

```bash
# Arch
sudo pacman -S make cups python-gobject gtk3 python-pycups poppler
# Debian / Ubuntu
sudo apt install make python3-gi gir1.2-gtk-3.0 python3-cups cups-client poppler-utils
```

```bash
git clone https://github.com/drewgrgich/print-cards.git
cd print-cards
make install        # checks for missing packages first
```

`make uninstall` removes it. For all users: `sudo make install PREFIX=/usr/local`.

Make sure `~/.local/bin` is on your `PATH`. print-cards then appears in your
app launcher and in the file manager's **Open With…** menu for PDFs. Your
default PDF viewer doesn't change.

## Use

```bash
print-cards                 # open the window
print-cards sheet.pdf       # open it with a file loaded
print-cards --test-page test.pdf --paper=A4    # write a size test page
print-cards --dry-run sheet.pdf --odd --tray1 --cardstock
                            # show the lp command without printing
```

| Variable | Meaning |
|---|---|
| `PRINT_CARDS_PRINTER` | Printer to start on, overriding the remembered one (`SILHOUETTE_PRINTER` also works) |
| `PRINT_CARDS_DIR` | Starting folder for the file picker, overriding the remembered one |

Settings are kept in `~/.config/print-cards/settings.json`.

## Why it happens

Most modern printers use CUPS' driverless (IPP Everywhere) support. Those
queues have no default for `print-scaling`. Some viewers, such as Okular, send
nothing at all when you choose "original size", so CUPS falls back to `auto`
and shrinks full-page PDFs to fit inside the printer's margins, by about 4%.
The PDF is fine; the print job just doesn't say what to do.

The fix is one option, `lp -o print-scaling=none`. print-cards always sends it.

If you only want your usual viewer to behave, try setting it as the default
for your printer instead:

```bash
lpoptions -p <printer> -o print-scaling=none              # just for you
sudo lpadmin -p <printer> -o print-scaling-default=none   # for everyone
```

Not every viewer respects these defaults, so check with the test page.

## Good to know

- Exact size means nothing is moved to fit. Anything in the margin your
  printer can't reach is cut off.
- Tested so far on an HP Color LaserJet Pro M478f-9f, where a 50 mm bar
  measured 50 mm from print-cards and 48 mm from Okular. Reports from other
  printers are welcome.

## Related projects

The scaling fix is well known; print-cards puts it in a small general-purpose
window. [cups-filters #108](https://github.com/OpenPrinting/cups-filters/issues/108)
describes the scaling values. PdfCraft and LeatherCAD fixed the same problem
inside their own apps, and label-printer-mcp does so for 4×6 labels.

## License

MIT — see [LICENSE](LICENSE).
