# Third-party software in StatExplore releases

StatExplore's own code is MIT-licensed (see LICENSE). The release builds (installer and portable
zip) also **bundle** the following software, unmodified, each under its own license:

| Component | License | Source |
|---|---|---|
| R 4.6.2 (`R\` folder) | GPL-2 / GPL-3 | https://cran.r-project.org/src/base/R-4/ |
| R packages (`rlib\` folder; exact list and versions in `rlib\packages.lock.json`) | Each package's own license, mostly GPL-2/GPL-3, some MIT/BSD (see each package's `DESCRIPTION` file) | https://cran.r-project.org/web/packages/ |
| flexplot 0.27.0 (`rlib\flexplot`, not on CRAN; since 1.4.0-alpha.4) | GPL-2 | https://github.com/dustinfife/flexplot (commit 15aae1b8bcf2440d8254377e947f0ba8a2e6168c) |
| lavaan 0.7-4, pbivnorm 0.6.0, quadprog 1.5-8, semTools 0.5-10 (`rlib\`; CFA/SEM engine, since 1.7.0; pinned in `r\packages_v170_additions.lock.json` with SHA-256) | GPL (>= 2) each (run as a separate R process; bundled unmodified) | https://cran.r-project.org/package=lavaan · https://cran.r-project.org/package=pbivnorm · https://cran.r-project.org/package=quadprog · https://cran.r-project.org/package=semTools |
| metafor 5.2-1, metadat 1.6-0, mathjaxr 2.0-0, pbapply 1.7-5, digest 0.6.39 (`rlib\`; meta-analysis engine, since 1.8.0; pinned in `r\packages_v180_additions.lock.json` with SHA-256) | GPL (>= 2) each, mathjaxr GPL-3 (run as a separate R process; bundled unmodified) | https://cran.r-project.org/package=metafor · https://cran.r-project.org/package=metadat · https://cran.r-project.org/package=mathjaxr · https://cran.r-project.org/package=pbapply · https://cran.r-project.org/package=digest |
| pscl 1.5.9 (`rlib\`; zero-inflated and hurdle count models, since 1.9.0; pinned in `r\packages_v190_additions.lock.json` with SHA-256) | GPL-2 (run as a separate R process; bundled unmodified) | https://cran.r-project.org/package=pscl |
| MathJax 4.0.0 (a copy is part of the R package mathjaxr, in its `doc\mathjax` folder; the release builds leave out the `doc` folders of R packages, so this copy is not in them) | Apache-2.0 (`doc\mathjax\LICENSE` in the package) | https://github.com/mathjax/MathJax · https://cran.r-project.org/package=mathjaxr |
| Python 3.11 runtime | PSF License | https://www.python.org/downloads/source/ |
| Qt 6 / PySide6 (Qt for Python) | LGPL-3.0 (used as dynamically linked libraries) | https://download.qt.io/official_releases/ · https://code.qt.io/cgit/pyside/pyside-setup.git |
| pandas, NumPy, SciPy, pyarrow, openpyxl, python-docx | BSD-3-Clause / BSD / MIT | https://pypi.org (each project's page) |
| pyreadstat (ReadStat) | Apache-2.0 / MIT | https://github.com/Roche/pyreadstat |
| matplotlib 3.11.2 (SEM path diagrams, since 1.7.0) | Matplotlib License (PSF-based; `_internal\matplotlib-3.11.2.dist-info\LICENSE`) | https://matplotlib.org · https://github.com/matplotlib/matplotlib |
| Fonts bundled with matplotlib (`mpl-data\fonts`): DejaVu, STIX, Last Resort HE, BaKoMa Computer Modern (cm*10) | DejaVu: Bitstream Vera / public-domain changes (`LICENSE_DEJAVU`); STIX and Last Resort HE: SIL Open Font License 1.1 (`LICENSE_STIX`); BaKoMa: BaKoMa fonts licence (free redistribution, unmodified) | https://dejavu-fonts.github.io · https://www.stixfonts.org · https://github.com/unicode-org/last-resort-font · https://github.com/matplotlib/matplotlib/tree/main/LICENSE |
| matplotlib dependencies: Pillow 13.0.0, kiwisolver 1.5.1, contourpy 1.3.3, fontTools 4.68.0, cycler 0.12.1, pyparsing 3.3.3, python-dateutil 4.0.0, packaging 26.3 | Pillow: MIT-CMU; kiwisolver, contourpy, cycler: BSD-3-Clause; fontTools, pyparsing: MIT; python-dateutil: BSD-3-Clause / Apache-2.0; packaging: Apache-2.0 or BSD-2-Clause | https://pypi.org (each project's page) |

Source code for the GPL and LGPL components is available at the links above, at the versions listed.
You may replace the bundled Qt libraries (in `_internal\PySide6`) with your own compatible build, as
permitted by the LGPL.
