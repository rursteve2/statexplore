.libPaths(c("<REPO>/r/library", "<REPO>/r/library_v160"))
invisible(parse(text = readLines("<TMP>/test_T04_sim_code_reproduces_a10/sim_body.R")))
source("<TMP>/test_T04_sim_code_reproduces_a10/sim_body.R")
