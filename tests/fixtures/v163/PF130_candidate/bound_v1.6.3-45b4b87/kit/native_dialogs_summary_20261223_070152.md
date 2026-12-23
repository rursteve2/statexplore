# Native file-dialog checks 20261223_070152

Platform: windows (automated on the real display by a separate UI Automation process; not a person's session)

**Overall: PASS** - 9 PASS, 0 FAIL, 0 BLOCKED of 9 declared

File dialogs: 7 native Windows dialog interaction(s) driven from a separate UI Automation process (7 completed, 0 not completed); 0 Qt widget dialog interaction(s) accepted in-process (offscreen: NOT a native-dialog test).

- PASS [N1.native.platform] the run uses the real Windows display: file dialogs are the native Windows dialogs: expected windows, actual windows
- PASS [N1.native.import_cancel] Import dataset: the native open dialog cancelled - nothing imported: expected (True, [], None), actual (True, [], None)
- PASS [N1.native.import_open] Import dataset: a CSV chosen in the native open dialog is imported (rows, variables): expected (True, [], 37, ['id', 'x', 'y', 'g']), actual (True, [], 37, ['id', 'x', 'y', 'g'])
- PASS [N1.native.save_as] Save project as: the native save dialog writes the project file; it reopens equal: expected (True, [], True, False, 37), actual (True, [], True, False, 37)
- PASS [N1.native.open_cancel] Open project: the native open dialog cancelled - the open project is kept: expected (True, [], True), actual (True, [], True)
- PASS [N1.native.open_project] Open project: a project chosen in the native open dialog is opened (its rows): expected (True, [], True, 23), actual (True, [], True, 23)
- PASS [N1.native.export_cancel] Reports > Export to folder: the native folder dialog cancelled - nothing written: expected (True, [], [], ''), actual (True, [], [], '')
- PASS [N1.native.export_folder] Reports > Export to folder: the folder chosen in the native dialog receives the files: expected (True, [], True, True), actual (True, [], True, True)
- PASS [N1.native.drivers] every native dialog was operated from a separate UI Automation process and closed by its own button (no in-process accept, no COMDLG32 crash: the process is alive): expected (7, 7, 0, True), actual (7, 7, 0, True)
