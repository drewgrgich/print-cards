PREFIX ?= $(HOME)/.local
BIN = $(DESTDIR)$(PREFIX)/bin
SHARE = $(DESTDIR)$(PREFIX)/share

.PHONY: install uninstall check-deps test

install: check-deps
	install -Dm755 print-cards "$(BIN)/print-cards"
	install -Dm644 print-cards.desktop "$(SHARE)/applications/print-cards.desktop"
	@[ -n "$(DESTDIR)" ] || update-desktop-database "$(SHARE)/applications" 2>/dev/null || true
	@[ -n "$(DESTDIR)" ] || case ":$$PATH:" in *":$(PREFIX)/bin:"*) ;; \
	  *) echo "Note: $(PREFIX)/bin is not on your PATH, so print-cards won't be found yet." ;; esac

uninstall:
	rm -f "$(BIN)/print-cards" "$(SHARE)/applications/print-cards.desktop"
	@[ -n "$(DESTDIR)" ] || update-desktop-database "$(SHARE)/applications" 2>/dev/null || true
	@echo "Settings, if any, are still in ~/.config/print-cards."

check-deps:
	@ok=1; \
	command -v lp >/dev/null && command -v lpstat >/dev/null || { echo "Missing: CUPS commands (lp, lpstat)"; ok=0; }; \
	python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' 2>/dev/null || { echo "Missing: GTK 3 for Python"; ok=0; }; \
	python3 -c 'import cups' 2>/dev/null || { echo "Missing: pycups"; ok=0; }; \
	command -v pdfinfo >/dev/null || echo "Optional: pdfinfo (poppler), used to check page sizes"; \
	[ $$ok = 1 ] || { echo; \
	  echo "Arch:          sudo pacman -S cups python-gobject gtk3 python-pycups poppler"; \
	  echo "Debian/Ubuntu: sudo apt install cups-client python3-gi gir1.2-gtk-3.0 python3-cups poppler-utils"; \
	  exit 1; }

test:
	python3 -m unittest discover tests
