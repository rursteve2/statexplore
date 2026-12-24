"""v1.7.0 CFA / SEM workspace (workstream gui, group A interface; OWN-170-02).

One model definition (analysis.sem SemModel in a state.SemSlot of Project.sem) is shared by every view:

    controller.py      SemController: the single owner of edits (validate -> SemSlot.set_model), undo / redo, compare
                       copies, stale state, background fit with cancel
    builder.py         guided builder (dataset, factors / indicators, regressions, covariances, groups, item treatment,
                       estimator / missing options limited to the registered combinations)
    diagram.py         editable path diagram (QGraphicsScene): latent ellipses, observed rectangles, directed paths,
                       covariance arcs, explicit residuals; add / remove / connect edit the same model
    syntax_panel.py    synchronized allowlist syntax (analysis.sem.syntax emit / parse; never executes R)
    preflight_panel.py analysis N vs imported N with reasons, groups, missing patterns, blockers
    results.py         results shell: renders the sx-sem-result contract's blocks generically; hooks for other groups
    page.py            the "CFA / SEM" page (registered by extensions/ws_sem_gui.py GUI_PAGES)
"""
