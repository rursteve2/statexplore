.libPaths(c("<REPO>/r/library", .libPaths()))
sx_probe_w <- character()
withCallingHandlers(source("analysis.R", local = globalenv(), encoding = "UTF-8"),
  warning = function(w) { sx_probe_w <<- c(sx_probe_w, conditionMessage(w)); invokeRestart("muffleWarning") })
sx_probe <- list()
sx_probe[["chi"]] <- tryCatch(I(as.numeric(unname(unlist(test$statistic)))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["p"]] <- tryCatch(I(as.numeric(unname(unlist(test$p.value)))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["V"]] <- tryCatch(I(as.numeric(unname(unlist(sqrt(unname(chisq.test(tab, correct = FALSE)$statistic) / (sum(tab) * (min(dim(tab)) - 1))))))), error = function(e) paste('ERROR', conditionMessage(e)))
writeLines(jsonlite::toJSON(list(values = sx_probe, warnings = I(sx_probe_w)), digits = I(17), auto_unbox = TRUE, na = 'null'), 'probe.json', useBytes = TRUE)
