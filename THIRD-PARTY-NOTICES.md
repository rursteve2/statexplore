# Third-party software in StatExplore releases

StatExplore's own code is MIT-licensed (see LICENSE). The release builds (installer and portable
zip) also **bundle** the following software, unmodified, each under its own license:

| Component | License | Source |
|---|---|---|
| R 4.6.2 (`R\` folder) | GPL-2 / GPL-3 | https://cran.r-project.org/src/base/R-4/ |
| R packages (`rlib\` folder; exact list and versions in `rlib\packages.lock.json`) | Each package's own license, mostly GPL-2/GPL-3, some MIT/BSD (see each package's `DESCRIPTION` file) | https://cran.r-project.org/web/packages/ |
| flexplot 0.27.0 (`rlib\flexplot`, not on CRAN; since 1.4.0-alpha.4) | GPL-2 | https://github.com/dustinfife/flexplot (commit 15aae1b8bcf2440d8254377e947f0ba8a2e6168c) |
| lavaan 0.7-4, pbivnorm 0.6.0, quadprog 1.5-8, semTools 0.5-10 (`rlib\`; CFA/SEM engine, since 1.7.0; pinned in `r\packages_v170_additions.lock.json` with SHA-256) | GPL (>= 2) each (run as a separate R process; bundled unmodified) | https://cran.r-project.org/package=lavaan · https://cran.r-project.org/package=pbivnorm · https://cran.r-project.org/package=quadprog · https://cran.r-project.org/package=semTools |
| Python 3.11 runtime | PSF License | https://www.python.org/downloads/source/ |
| Qt 6 / PySide6 (Qt for Python) | LGPL-3.0 (used as dynamically linked libraries) | https://download.qt.io/official_releases/ · https://code.qt.io/cgit/pyside/pyside-setup.git |
| pandas, NumPy, SciPy, pyarrow, openpyxl, python-docx | BSD-3-Clause / BSD / MIT | https://pypi.org (each project's page) |
| pyreadstat (ReadStat) | Apache-2.0 / MIT | https://github.com/Roche/pyreadstat |

Source code for the GPL and LGPL components is available at the links above, at the versions listed.
You may replace the bundled Qt libraries (in `_internal\PySide6`) with your own compatible build, as
permitted by the LGPL.
