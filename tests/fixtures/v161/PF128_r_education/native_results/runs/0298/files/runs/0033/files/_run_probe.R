.libPaths(c("<REPO>/r/library", .libPaths()))
sx_probe_w <- character()
withCallingHandlers(source("analysis.R", local = globalenv(), encoding = "UTF-8"),
  warning = function(w) { sx_probe_w <<- c(sx_probe_w, conditionMessage(w)); invokeRestart("muffleWarning") })
sx_probe <- list()
sx_probe[["or"]] <- tryCatch(I(as.numeric(unname(unlist(or)))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["lo"]] <- tryCatch(I(as.numeric(unname(unlist(exp(log(or) - qnorm(0.975) * se_or))))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["p"]] <- tryCatch(I(as.numeric(unname(unlist(fisher.test(tab)$p.value)))), error = function(e) paste('ERROR', conditionMessage(e)))
writeLines(jsonlite::toJSON(list(values = sx_probe, warnings = I(sx_probe_w)), digits = I(17), auto_unbox = TRUE, na = 'null'), 'probe.json', useBytes = TRUE)
