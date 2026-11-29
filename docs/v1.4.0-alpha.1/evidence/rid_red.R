# v1.3.6 emits draw row ids as plain numbers (row_id = c(..., 100000, ...)) and looks them up with
# match(as.character(dr$row_id), rownames(sx_val_full)) (validate.py R_VALIDATE, bootstrap chunk)
sx_val_full <- data.frame(y = seq_len(100000))
dr <- data.frame(b = c(1, 1, 1), row_id = c(99999, 100000, 100000))
m <- match(as.character(dr$row_id), rownames(sx_val_full))
cat("as.character:", as.character(dr$row_id), "\nmatch:", m, "\nrows kept:", sum(!is.na(m)), "of", nrow(dr), "\n")
sx_vfold <- c(1, 0); names(sx_vfold) <- c(99999, 100000)
cat("fold names:", names(sx_vfold), " fold of row 100000:", unname(sx_vfold["100000"]), "\n")
