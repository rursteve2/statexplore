import csv, json
import os as _os
# repository root of THIS worktree (gen/ -> binding -> v1.6.0 -> docs -> root); was the bind worktree's absolute path
_ROOT = _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', '..', '..', '..'))
_R = lambda *p: _os.path.join(_ROOT, *p)  # noqa: E731
lock = json.load(open(_R('r', 'packages.lock.json')))['packages']
SHA = dict(GLMMadaptive="66438956e8c20496e9ea0cfd726e61979b8cf1a176cf9459fdadd20f2a4d38fe", glmmTMB="44a8deb016d66daa365931a263391c24131a5457bc3ebd67c9398e8acbb3bfe9", RTMB="1c1e9d4c227efebc28197849fdf08f53ab35c0e493844481d673ebb556dbb2a4", TMB_1_9_27="0ead6346f072699838513dbbd80055bb47743cad1bd0667ebe79e81c963cfcab", lavaan="42e45e60316b8b5ade1254e461e18cb7c605f0a254d7255ba573be8d7b68ce26", pbivnorm="380f12a4b28c0d2e86e68a6848c2c50e737189215be7276769e219485268baa8", quadprog="1e0c2ec709e36b0e74e936185726d811956202f1f61a2bc1c6d2f1dc997540ea", jomo="1db3767571d383992fc1826e4ceb667fe57aab6b57527fbe46f8340b39097241", pan="58abb95592612fd7d3c7d5c6896bab8968bb47b9860f8415efcf0be0bdd225b3", mitml="b02f4026164baa572cf78c891b67c220812239ade20728bf581445537d444cb7", irr="bb3ed8d089194ae2c7b6ac23456fa243e2ab610904bfe7530a9b4e33d3698258", lpSolve="170c22d63535e71ec166ff33cbf8e3e52434b930e5fed906b09c16b41e16ba0e", irrCAC="3a7682c44ad96644f5f007e4824264372ee3b1939e1b623674c06831803fe993", polycor="224ce5dc8e4e9abb0303fc49e99b38a3cc6934893f84e46d40b1aaf06f654b49", admisc="bd208084af23a024d1b220e0155290339e356c27062ff5b8d4b0737efe7addc1", statmod="838d980ce4a8299f9c85a0e1f8d433cfe95dff8b1fa394a710eb7bb45e06f86c", haven="e748fe4557fc53db07d1395b2774434cc9850a02f51774911166adb12b5d3a09", hms="acd4203d57cf7292d27be801cee91a4ed2f054b28a0879b0a8940c4b68d37c1c")
B = "BUNDLED_BASELINE (historical lock, unchanged)"
BA = "BUNDLED_APPROVED_ADDITION_1.5.0 (unchanged)"
BR = "BASE_R_RECOMMENDED (ships with R 4.6.2; in historical lock)"
rows = [
 ("psych", lock['psych'], B, "GPL-2.0-or-later", "R01-R08 (alpha, polychoric/tetrachoric, omega SL), F02-F08 (fa, KMO cross-check, cor.smooth, mixedCor, factor scores)", "already bundled"),
 ("GPArotation", lock['GPArotation'], B, "GPL-2.0-or-later", "F07-F08 rotations incl. geomin, bifactor (R03)", "already bundled"),
 ("lme4", lock['lme4'], B, "GPL-2.0-or-later", "A06, A08, L02-L12, M01-M05, P01-P03, I03 (2l.lmer/2l.bin), V01", "already bundled"),
 ("lmerTest", lock['lmerTest'], B, "GPL-2.0-or-later", "L02/L03/L11 Satterthwaite df", "already bundled"),
 ("pbkrtest", lock['pbkrtest'], B, "GPL-2.0-or-later", "L11 Kenward-Roger, PBmodcomp parametric bootstrap LRT", "already bundled"),
 ("mmrm", lock['mmrm'], B, "Apache-2.0", "L08 cs/ar1/ar1h/csh/toep/us, I04.pool.mmrm.fixed", "already bundled"),
 ("ordinal", lock['ordinal'], B, "GPL-2.0-or-later", "L05 clmm routes", "already bundled"),
 ("geepack", lock["geepack"], B, "GPL-3.0-or-later", "P02.power.gee, I04.pool.gee.fixed", "already bundled"),
 ("mvtnorm", lock['mvtnorm'], B, "GPL-2.0-only", "R06 Green-Yang categorical omega, M04 joint MC draws", "already bundled"),
 ("detectseparation", lock['detectseparation'], B, "GPL-3.0-only", "L05.refuse.separation", "already bundled"),
 ("survey", lock['survey'], B, "GPL-2.0-only OR GPL-3.0-only", "I08 feasibility route", "already bundled"),
 ("mitools", lock['mitools'], B, "GPL-2.0-only", "I08 MIcombine", "already bundled"),
 ("emmeans", lock["emmeans"], B, "GPL-2.0-only OR GPL-3.0-only", "L09/M05 simple slopes (inherited _slopes)", "already bundled"),
 ("mice", "3.20.0", BA, "GPL-2.0-or-later", "I01-I06 incl. built-in 2l.norm/2l.lmer/2l.bin/2lonly.* (no extra package needed)", "already bundled; 2l.pan would need pan (not proposed)"),
 ("matrixStats", "1.5.0", BA, "Artistic-2.0", "dependency of GLMMadaptive", "already bundled (flexplot dependency)"),
 ("stats/splines/parallel", "4.6.2", "BASE_R", "GPL-2.0-or-later", "direct formulas, factanal, promax, varimax, ns/bs, L'Ecuyer streams", "base R"),
 ("nlme", lock['nlme'], BR, "GPL-2.0-or-later", "L08 gls/lme correlation and variance structures, nonlinear SSasymp/SSlogis, M01 stacked model", "base-recommended"),
 ("MASS", lock['MASS'], BR, "GPL-2.0-only OR GPL-3.0-only", "MC multivariate normal draws, glmer.nb support", "base-recommended"),
 ("boot", lock['boot'], BR, "Unlimited", "optional BCa cross-check (production uses direct index matrices)", "base-recommended"),
 ("Matrix", lock['Matrix'], BR, "GPL-2.0-or-later", "lme4 dependency", "base-recommended"),
]
out = []
for p, v, st, lic, routes, note in rows:
    out.append(dict(package=p, version=v, status=st, license_spdx=lic, redistribution_note="bundled unmodified in rlib/ (or R/library), separate program, source link in THIRD-PARTY-NOTICES", new_transitive_deps="none", compiled_dll="(existing)", cran_win_binary_zip_sha256="(existing bundle)", routes=routes, necessity=note))
add = [
 ("GLMMadaptive", "0.9-9", "PROPOSED_PRODUCTION_ADDITION", "GPL-3.0-or-later", "GPL-3: bundle unmodified, list in THIRD-PARTY-NOTICES with CRAN source link; MIT app code runs it as a separate R process (aggregate, no linking)", "none (Imports MASS, nlme, parallel, matrixStats: all bundled)", "none (pure R)", SHA['GLMMadaptive'], "L04 *.aghq (NB2, Poisson multi-RE), L05.glmm.gamma.log.aghq, L10.pred.marginal.glmm.glmmadaptive, P02.power.nb2 (option)", "Only CRAN implementation of adaptive Gauss-Hermite integrated ML for NB2/Gamma/Poisson GLMMs with vector random effects and offsets; lme4 AGHQ is limited to a scalar random intercept and binomial/Poisson; a direct-formula AGHQ for vector RE in generated R would be a new numerical engine without a native reference. Verified loading with the bundled lib on R 4.6.2 (no warnings)."),
 ("irr", "0.85", "ORACLE_ONLY (separate oracle library, never bundled)", "GPL-2.0-or-later", "not distributed", "lpSolve 5.6.23 (LGPL-2.0, DLL lpSolve.dll)", "none", SHA['irr'], "oracle for A01-A05 (kappa2, kappam.fleiss/light, kripp.alpha, kendall, icc)", "production uses direct formulas"),
 ("lpSolve", "5.6.23", "ORACLE_ONLY", "LGPL-2.0-only", "not distributed", "-", "lpSolve.dll", SHA['lpSolve'], "irr dependency", "-"),
 ("irrCAC", "1.4", "ORACLE_ONLY", "GPL-2.0-or-later", "not distributed", "none (dplyr, magrittr, tidyr, stringr, tibble bundled)", "none", SHA['irrCAC'], "oracle for A03 Gwet AC1/AC2 and Krippendorff", "production uses direct formulas"),
 ("polycor", "0.8-2", "ORACLE_ONLY", "GPL-2.0-or-later", "not distributed", "admisc 0.42 (GPL-3, DLL admisc.dll)", "none", SHA['polycor'], "oracle for F03/R06 polychoric/polyserial ML", "-"),
 ("admisc", "0.42", "ORACLE_ONLY", "GPL-3.0-or-later", "not distributed", "-", "admisc.dll", SHA['admisc'], "polycor dependency", "-"),
 ("statmod", "1.5.2", "ORACLE_ONLY", "GPL-2.0-only OR GPL-3.0-only", "not distributed", "none", "statmod.dll", SHA['statmod'], "gauss.quad nodes for independent quadrature oracles (L04/L05/L10)", "numpy hermgauss is the primary oracle; statmod as second"),
 ("lavaan", "0.7-4", "ORACLE_ONLY (production: OWNER DECISION D3, recommended NO)", "GPL-2.0-or-later", "if bundled: GPL, unmodified", "pbivnorm 0.6.0 (DLL), quadprog 1.5-8 (DLL); mnormt, numDeriv, MASS bundled", "none (deps have DLLs)", SHA['lavaan'], "oracle: R02 congeneric omega (ML CFA), R06 categorical omega (WLSMV) cross-check; production only for confirmatory bifactor omega_h (R03) if approved", "CFA/SEM workspace is v1.8 scope; not necessary for any IMPLEMENT route"),
 ("pbivnorm", "0.6.0", "ORACLE_ONLY", "GPL-2.0-or-later", "-", "-", "pbivnorm.dll", SHA['pbivnorm'], "lavaan dependency", "-"),
 ("quadprog", "1.5-8", "ORACLE_ONLY", "GPL-2.0-or-later", "-", "-", "quadprog.dll", SHA['quadprog'], "lavaan dependency", "-"),
 ("glmmTMB", "1.1.15.2", "REJECTED_FOR_PRODUCTION; ORACLE_ONLY (OWNER DECISION D2)", "AGPL-3.0-only", "AGPL-3 redistribution permitted unmodified with source offer; licence differs from every bundled package", "RTMB 3.0 (GPL>=2, DLL RTMB.dll, LinkingTo Rcpp/TMB/RcppEigen)", "glmmTMB.dll", SHA['glmmTMB'], "oracle: L04 NB2/Poisson Laplace (independent TMB implementation), L05 Gamma", "CRAN binary built against TMB 1.9.27; bundled TMB is 1.9.25 -> 'package version mismatch' warning on load (verified 2026-12-14). Fix requires changing a baseline package version (TMB) or a source build with Rtools: both change the ATA baseline rule. lme4::glmer.nb + GLMMadaptive cover the routes."),
 ("RTMB", "3.0", "ORACLE_ONLY", "GPL-2.0-or-later", "-", "-", "RTMB.dll", SHA['RTMB'], "glmmTMB dependency", "-"),
 ("TMB", "1.9.27", "ORACLE_ONLY (oracle library copy; bundled TMB 1.9.25 unchanged)", "GPL-2.0-only", "-", "-", "TMB.dll", SHA['TMB_1_9_27'], "glmmTMB ABI match inside the oracle library only", "-"),
 ("jomo", "2.7-6", "NOT_PROPOSED (OWNER DECISION D7)", "GPL-2.0-only", "if bundled: GPL, unmodified", "none (lme4, survival, MASS, ordinal, tibble bundled)", "jomo.dll", SHA['jomo'], "would enable I03 multilevel ordinal/nominal imputation (refused as i03.multilevel_categorical otherwise)", "joint-model engine with its own validation burden"),
 ("pan", "2.0", "NOT_PROPOSED", "GPL-3.0-only", "-", "none", "pan.dll", SHA['pan'], "mice 2l.pan", "2l.lmer/2l.norm cover the homoscedastic/heteroscedastic continuous cases"),
 ("mitml", "0.4-5", "NOT_PROPOSED", "GPL-2.0-or-later", "-", "pan, jomo, haven 2.6.0 (DLL), hms 1.1.4", "none", SHA['mitml'], "-", "pooling is done by mi/pooling.py (independently verified)"),
 ("simr", "1.0.11", "NOT_PROPOSED", "GPL-2.0-or-later", "-", "binom, iterators, plotrix, RLRsim", "-", "", "-", "simulation power is generated directly (design/simulate.py) to control failure accounting and RNG streams"),
 ("DescTools / DHARMa / miceadds / EFAtools", "-", "NOT_PROPOSED", "-", "-", "DescTools 27 new deps incl. httr/openssl/curl; DHARMa 40 incl. shiny/plotly", "-", "", "-", "direct formulas used (CCC, simulated residuals, PA)"),
]
for p, v, st, lic, red, deps, dll, h, routes, nec in add:
    out.append(dict(package=p, version=v, status=st, license_spdx=lic, redistribution_note=red, new_transitive_deps=deps, compiled_dll=dll, cran_win_binary_zip_sha256=h, routes=routes, necessity=nec))
w = csv.DictWriter(open(_R('docs', 'v1.6.0', 'binding', 'PACKAGE_REGISTER.csv'), 'w', encoding='utf-8', newline=''), fieldnames=list(out[0]))
w.writeheader(); w.writerows(out); print(len(out))
