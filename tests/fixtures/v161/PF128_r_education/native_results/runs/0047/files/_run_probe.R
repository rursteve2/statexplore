.libPaths(c("<REPO>/r/library", .libPaths()))
sx_probe_w <- character()
withCallingHandlers(source("analysis.R", local = globalenv(), encoding = "UTF-8"),
  warning = function(w) { sx_probe_w <<- c(sx_probe_w, conditionMessage(w)); invokeRestart("muffleWarning") })
sx_probe <- list()
sx_probe[["b"]] <- tryCatch(I(as.numeric(unname(unlist(fit$beta[1])))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["se"]] <- tryCatch(I(as.numeric(unname(unlist(summary(fit)$coefficients[names(fit$beta)[1], 2])))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["th"]] <- tryCatch(I(as.numeric(unname(unlist(fit$alpha[1])))), error = function(e) paste('ERROR', conditionMessage(e)))
writeLines(jsonlite::toJSON(list(values = sx_probe, warnings = I(sx_probe_w)), digits = I(17), auto_unbox = TRUE, na = 'null'), 'probe.json', useBytes = TRUE)
