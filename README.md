# SimplySportsBar (SSB), by reali22

Live, upcoming and finished scores in a small bar over live TV on Enigma2
receivers (OpenATV, including 8.1 with GLES and WQHD, OpenPLi and others), with football animations beside
the bar: goals with real finishes and celebrations, VAR checks, red cards
and the referee's whistles. Derived from the SimplySports mini bars.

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

On the receiver (telnet or SSH):

```sh
wget -q --no-check-certificate https://raw.githubusercontent.com/Ahmed-Mohammed-Abbas/SimplySportsBar-SSB/main/installer.sh -O - | /bin/sh
```

Then restart the GUI. You can also install the `.ipk` from the Releases
page: copy it to `/tmp` and run `opkg install /tmp/<file>.ipk`.

## Update

The bar checks this repository once a day and shows a short notice when a
new version is out. Install it from **MENU > Advanced settings > Updates >
Check for updates**; the bar offers to restart the GUI when it is done.

## Privacy

Once a day the bar records that it is in use in SimplySports' database: a
receiver ID (made from the network address, not the address itself), the
version, the dates, and whether SimplySports is installed. Turn it off with
**Advanced settings > Receiver > Register this receiver**.

## Publishing a new version (for the maintainer)

The plugin's files live at the top of this repository, like SimplySports:

| File | What it is |
| --- | --- |
| `version.txt` | The version on its first line (for example `1.3.2`). The bar compares it with its own. |
| `files.txt` | The plugin files, one per line. An update downloads exactly these. |
| `installer.sh` | The one-line installer above. |
| `plugin.py`, `ssb_*.py`, `__init__.py`, `plugin.png`, `splash.jpg` | The plugin itself. |

To publish a new version:

1. Raise `VERSION` in `ssb_config.py` and put the same version in
   `version.txt` (the build script does both: it writes every file above
   into its `github` folder, with `version.txt` read from `ssb_config.py`).
2. On GitHub, open the repository, choose **Add file > Upload files**, drop
   in every file from the `github` folder and commit them together. (If you
   upload in several steps, upload `version.txt` last.)
3. Optionally attach the `.ipk` to a new release on the **Releases** page.

Receivers see the new version within a day (or at once with *Check for
updates*). GitHub's raw-file cache can take a few minutes to catch up after
an upload; until the downloaded `ssb_config.py` says the version that
`version.txt` announced, the bar installs nothing and asks to try again a
few minutes later, so old and new files are never mixed.

## Credits

SimplySportsBar is made by reali22. Scores from ESPN.
