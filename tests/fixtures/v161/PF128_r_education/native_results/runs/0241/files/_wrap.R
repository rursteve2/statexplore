.libPaths(c(.libPaths()[1], "<REPO>/r/library_v160", .libPaths()[-1]))
source("analysis.R", local = globalenv(), encoding = "UTF-8")
