.libPaths(c("<REPO>/r/library", .libPaths()))
sx_probe_w <- character()
withCallingHandlers(source("analysis.R", local = globalenv(), encoding = "UTF-8"),
  warning = function(w) { sx_probe_w <<- c(sx_probe_w, conditionMessage(w)); invokeRestart("muffleWarning") })
sx_probe <- list()
sx_probe[["m"]] <- tryCatch(I(as.numeric(unname(unlist(psych::describe(your_data[, c('score (pre)', 'log(x)')])$mean[1])))), error = function(e) paste('ERROR', conditionMessage(e)))
sx_probe[["sd"]] <- tryCatch(I(as.numeric(unname(unlist(psych::describe(your_data[, c('score (pre)', 'log(x)')])$sd[2])))), error = function(e) paste('ERROR', conditionMessage(e)))
writeLines(jsonlite::toJSON(list(values = sx_probe, warnings = I(sx_probe_w)), digits = I(17), auto_unbox = TRUE, na = 'null'), 'probe.json', useBytes = TRUE)
