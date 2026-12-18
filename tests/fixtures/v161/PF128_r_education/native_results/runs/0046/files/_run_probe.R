.libPaths(c("<REPO>/r/library", .libPaths()))
sx_probe_w <- character()
withCallingHandlers(source("analysis.R", local = globalenv(), encoding = "UTF-8"),
  warning = function(w) { sx_probe_w <<- c(sx_probe_w, conditionMessage(w)); invokeRestart("muffleWarning") })
sx_probe <- list()
sx_probe[["b1"]] <- tryCatch(I(as.numeric(unname(unlist(coef(fit)[2])))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["se2"]] <- tryCatch(I(as.numeric(unname(unlist(summary(fit)$coefficients[3, 2])))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["orlo"]] <- tryCatch(I(as.numeric(unname(unlist(exp(ci[2, 1]))))), error = function(e) paste('ERROR', conditionMessage(e)))
writeLines(jsonlite::toJSON(list(values = sx_probe, warnings = I(sx_probe_w)), digits = I(17), auto_unbox = TRUE, na = 'null'), 'probe.json', useBytes = TRUE)
