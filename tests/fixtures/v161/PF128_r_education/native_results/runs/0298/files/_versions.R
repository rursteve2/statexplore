.libPaths(c("<REPO>/r/library", "<REPO>/r/library_v160"))
p <- c("GLMMadaptive", "GPArotation", "MASS", "afex", "car", "detectseparation", "emmeans", "geepack", "ggplot2", "irr", "irrCAC", "jsonlite", "lme4", "lmerTest", "lmtest", "mclogit", "mice", "mmrm", "mvtnorm", "nlme", "nnet", "ordinal", "pbkrtest", "ppcor", "psych", "sandwich", "survey")
v <- vapply(p, function(x) tryCatch(as.character(packageVersion(x)), error = function(e) 'not installed'), '')
cat(jsonlite::toJSON(list(r = R.version.string, packages = as.list(v)), auto_unbox = TRUE))
