# SimplySportsBar (SSB), by reali22

Live, upcoming and finished scores in a small bar over live TV, with
football animations beside the bar: goals with real finishes and
celebrations, VAR checks, red cards and the referee's whistles. Derived
from the SimplySports mini bars.

**One version for both systems:**

| System | Images and receivers | Package |
| --- | --- | --- |
| **Enigma2 (E2)** | OpenATV (including 8.1 with GLES and WQHD), OpenPLi and similar images | `.ipk` |
| **DreamOS (DMOS)** | Dreambox One, Two, DM900, DM920 and similar | `.deb` |

A Dreambox that runs OpenATV or OpenPLi instead of DreamOS takes the `.ipk`.

* **Simple settings** for everyone (look, appearance, accent colour, size,
  position, which matches) and **Advanced settings** for every detail.
* A **match timeline** under each match: filled to the minute reached, with
  goals and cards at their minutes.
* Bars along the top or bottom, in a corner, or **down the side** as match
  cards; Apple-style looks (Liquid Glass, Clear, Tinted, Solid).
* Works alone, or alongside **SimplySports**: the same leagues, favourite
  teams and language, the scores SimplySports already has, and one receiver
  ID for both.

## Install

### One command, for both systems

On the receiver (telnet or SSH). It finds out by itself whether the
receiver runs Enigma2 or DreamOS:

```sh
wget -q --no-check-certificate https://raw.githubusercontent.com/Ahmed-Mohammed-Abbas/SimplySportsBar-SSB/main/installer.sh -O - | /bin/sh
```

Then restart the GUI (on DreamOS: `systemctl restart enigma2`).

### Or a package

| System | Download |
| --- | --- |
| **Enigma2 (E2)** | [enigma2-plugin-extensions-simplysportsbar_1.4.0_all.ipk](https://github.com/Ahmed-Mohammed-Abbas/SimplySportsBar-SSB/raw/main/packages/enigma2-plugin-extensions-simplysportsbar_1.4.0_all.ipk) |
| **DreamOS (DMOS)** | [enigma2-plugin-extensions-simplysportsbar_1.4.0_all.deb](https://github.com/Ahmed-Mohammed-Abbas/SimplySportsBar-SSB/raw/main/packages/enigma2-plugin-extensions-simplysportsbar_1.4.0_all.deb) |

Copy it to `/tmp` on the receiver.

**Enigma2 (E2)**

```sh
opkg install /tmp/enigma2-plugin-extensions-simplysportsbar_1.4.0_all.ipk
```

Then restart the GUI.

**DreamOS (DMOS)**

```sh
dpkg -i /tmp/enigma2-plugin-extensions-simplysportsbar_1.4.0_all.deb
systemctl restart enigma2
```

If `dpkg` names missing packages, run this before the restart:

```sh
apt-get update && apt-get -f -y install
```

## Update

The bar checks this repository once a day and shows a short notice when a
new version is out, on both systems. Install it from **MENU > Advanced
settings > Updates > Check for updates**; the bar offers to restart the GUI
when it is done.

## New in 1.4.0

* **DreamOS**: the bar, its menus, settings, animations and updates now run
  on Dreambox receivers with DreamOS too, in English and Arabic.
* For every image: three-letter team names are no longer cut in the
  scoreboard look with four matches, the GOAL badge goes away when VAR takes
  the goal back, and all button texts fit.

DreamOS support is new. If something looks wrong on your Dreambox, please
open an issue with the model, the image and the output of:

```sh
journalctl -u enigma2 | grep -A20 SimplySportsBar
```

## Privacy

Once a day the bar records that it is in use in SimplySports' database: a
receiver ID (made from the network address, not the address itself), the
version, the dates, and whether SimplySports is installed. Turn it off with
**Advanced settings > Receiver > Register this receiver**.

## Publishing a new version (for the maintainer)

The plugin's files live at the top of this repository, like SimplySports.
Both systems use the same files:

| File | What it is |
| --- | --- |
| `version.txt` | The version on its first line (for example `1.4.0`). The bar compares it with its own. |
| `files.txt` | The plugin files, one per line. An update downloads exactly these. |
| `installer.sh` | The one-line installer above. |
| `plugin.py`, `ssb_*.py`, `__init__.py`, `plugin.png`, `plugin_wqhd.png`, `splash.jpg` | The plugin itself. `ssb_dream.py` is read on DreamOS only. |
| `packages/` | The version as a package: `.ipk` for Enigma2, `.deb` for DreamOS. |

To publish a new version:

1. Raise `VERSION` in `ssb_config.py` and put the same version in
   `version.txt` (the build script does both: it writes every file above
   into its `github` folder, with `version.txt` read from `ssb_config.py`).
2. On GitHub, open the repository, choose **Add file > Upload files**, drop
   in every file from the `github` folder and commit them together. (If you
   upload in several steps, upload `version.txt` last.)
3. Put the new `.ipk` (Enigma2) and `.deb` (DreamOS) into the `packages`
   folder in place of the old ones, and change the version in the links and
   commands under *Or a package*.

Receivers see the new version within a day (or at once with *Check for
updates*). GitHub's raw-file cache can take a few minutes to catch up after
an upload; until the downloaded `ssb_config.py` says the version that
`version.txt` announced, the bar installs nothing and asks to try again a
few minutes later, so old and new files are never mixed.

## Credits

SimplySportsBar is made by reali22. Scores from ESPN.
