import csv, collections
import os as _os
# repository root of THIS worktree (gen/ -> binding -> v1.6.0 -> docs -> root); was the bind worktree's absolute path
_ROOT = _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', '..', '..', '..'))
_R = lambda *p: _os.path.join(_ROOT, *p)  # noqa: E731
fin = list(csv.DictReader(open(_R('docs', 'v1.5.1', 'capability_register_v1.5.1.csv'), encoding='utf-8')))
snap = list(csv.DictReader(open('/mnt/e/sx_v160_work/in/References/v151_Build_Snapshot/capability_register_v1.5.1.csv', encoding='utf-8')))
assert [r['id'] for r in fin] == [r['id'] for r in snap] and len(fin) == 299
routes = {r['route_id'] for r in csv.DictReader(open(_R('docs', 'v1.6.0', 'binding', 'ROUTE_ROSTER.csv'), encoding='utf-8'))}
E, S = "EXTENDED_BY_ROUTE", "SUPERSEDED_CONDITIONAL"
M = {
 "C-03": (E, "V04.transfer.spec_seed;V04.transfer.confirmation", "AMD transfer extended to new mixed/GLMM candidates"),
 "C-07": (E, "R10.assistant.workflow;L01.builder.guided", "Guided Assistant gains cards for new workspaces"),
 "C-08": (E, "V02.validation.glmm;V02.validation.clmm;V02.validation.mmrm;V02.cv.time.forward;V02.cv.crossed.new_level", "42A-02 deferrals of GLMM/CLMM/MMRM validation replaced only if the conditional V02 routes pass; survey stays deferred"),
 "C-10": (E, "V01.amd.lmm.random_structure;V01.amd.glmm.count", "integration with new route families"),
 "D-01": (E, "L12.plot.trajectory;L10.pred.marginal.glmm.quadrature", "new Studio plot kinds (loading heatmaps, scree/PA, BA, trajectories)"),
 "D-10": (E, "L10.pred.conditional;L10.pred.fixed_only;L10.pred.marginal.glmm.quadrature;L10.pred.new_group", "PRED-MIXED-MARGINAL refusal for GLMM population predictions replaced by verified quadrature route (conditional on PF118)"),
 "D-12": (E, "T04.code.reliability;T04.code.lmm_extended", "R code for new routes"),
 "AUD19-04-DEFAULT": (E, "L07.growth.quadratic.centered", "default retained"),
 "TYPED-SCHEMA-0.11": (E, "D01.derive.lineage.dag", "new typed kinds need schema 0.12; 0.11 and older readers unchanged; older app refuses 0.12"),
 "UI-DISC-STRUCTURE": (E, "V01.amd.covariance", "more structures offered; refusal id retained for the rest"),
 "V150-C-02": ("UNCHANGED", "", ""),
 "V150-C-03": (E, "I01.pmm.guidance.tail;I02.items.polr;I03.2l.norm;I03.2l.lmer;I03.2l.bin;I03.2lonly.norm", "new methods added to METHODS; v1.5.1 plans replay unchanged"),
 "V150-C-04": (E, "I04.pool.lmm.fixed;I04.pool.glmm.fixed;I04.pool.contrast.custom;I07.gui.custom_contrast;I07.gui.joint_test", "custom contrast/joint-test GUI gap closed (I07)"),
 "V150-C-05": (E, "I07.sensitivity.delta_grid_locked;I07.sensitivity.complete_case;I07.sensitivity.alt_plan", ""),
 "V150-C-06": (E, "V03.train_only.mi;V03.refuse.pooled_selection", "MI+AMD validation (r19) conditional; selection (r18) stays refused"),
 "V150-C-07": (E, "T01.lessons.R_reliability;T02.sim.alpha_omega_items;T03.examples.synthetic", "Teaching library extended (new lesson/sim ids; library schema version bump if needed)"),
 "V150-C-08": (E, "T04.code.reliability;T05.edu.mixed.mblogit", ""),
 "V150-C-09": (E, "X01.p_format.no_false_zero;X01.alpha_boundary", "INT-151-07/08 conditions"),
 "V150-C-11": (E, "X01.historical_notice", "every new refusal visible with stable id"),
 "V150-C-13": (E, "D01.derive.lineage.dag;D02.scale.versioning", "project format versioned for lineage/scale definitions; older readers preserved"),
 "V151-C-05": (E, "I07.gui.margin_decision", ""),
 "V151-C-08": (E, "P03.recruitment.per_arm", "exact rounding reused by simulation planning"),
 "mi.plan.method_ineligible": (E, "I03.2l.norm;I03.2l.bin;I02.items.polr", "eligibility table extended"),
 "mi.plan.method_unknown": (E, "I03.2l.norm;I03.2l.lmer", "verified 2l methods become known"),
 "mi.plan.single_level_fcs": (E, "I03.refuse.flatten;I03.2l.norm", "warning kept; design-aware alternative offered"),
 "mi.plan.few_donors": (E, "I01.pmm.guidance.tail", ""),
 "mi.design.weights_clusters": (E, "I03.2l.lmer;I04.pool.lmm.fixed;I08.survey.design_predictors", "refusal retained for unverified designs"),
 "mi.route.r12": (E, "I04.pool.lmm.fixed;I04.pool.mmrm.fixed", ""),
 "mi.route.r12.refused": (S, "I04.pool.lmm.fixed;I04.pool.mmrm.fixed", "refusal remains for configurations outside the accepted I04 routes"),
 "mi.route.r13": (E, "I04.pool.glmm.fixed;I04.pool.gee.fixed", "CLMM pooling stays refused"),
 "mi.route.r13.refused": (S, "I04.pool.glmm.fixed;I04.pool.gee.fixed", "refusal remains for CLMM / unverified"),
 "mi.route.r14": (E, "I08.survey.design_predictors", "feasibility route; owner decision D4"),
 "mi.route.r14.refused": (S, "I08.survey.design_predictors", "only if owner accepts D4 option A and PF122 passes"),
 "mi.route.r15": ("UNCHANGED", "I08.refuse.mediation", "re-affirmed"),
 "mi.route.r15.refused": ("UNCHANGED", "I08.refuse.mediation", "re-affirmed"),
 "mi.route.r16": (E, "I05.pool.alpha.transformed;I05.pool.icc.fisher_z", ""),
 "mi.route.r16.refused": (S, "I05.pool.alpha.transformed;I05.pool.icc.fisher_z", "refusal remains for EDA and unverified coefficients"),
 "mi.route.r18": ("UNCHANGED", "V03.refuse.pooled_selection", "re-affirmed"),
 "mi.route.r18.refused": ("UNCHANGED", "V03.refuse.pooled_selection", "re-affirmed"),
 "mi.route.r19": (E, "V03.train_only.mi;V03.perturbation.invariance", ""),
 "mi.route.r19.refused": (S, "V03.train_only.mi", "continuous targets only; categorical ignore= leak stays refused (v03.mi.ignore_categorical_leak)"),
 "mi.route.r20": (E, "I03.2l.norm;I03.2l.lmer;I03.2l.bin;I03.2lonly.norm;I03.2lonly.pmm;I03.wide.longitudinal", ""),
 "mi.route.r20.refused": (S, "I03.2l.norm;I03.2l.lmer;I03.2l.bin", "refusal remains: crossed, 3-level, multilevel multicategory, irregular wide"),
 "mi.route.r22": (E, "I08.refuse.remaining", "inventory re-enumerated"),
 "mi_pool:alpha": (S, "I05.pool.alpha.transformed", "pooled alpha only after PF123 calibration"),
 "edu.mixed.mblogit": (S, "T05.edu.mixed.mblogit", "conditional"),
 "edu.other.mixed_comparison": (S, "T05.edu.other.mixed_comparison", "conditional"),
 "edu.other.model_comparison": (S, "T05.edu.other.model_comparison", "conditional"),
 "edu.other.approach_comparison": (S, "T05.edu.other.approach_comparison", "conditional"),
 "edu.other.count": (S, "T05.edu.other.count", "conditional"),
 "edu.eda.eda_plot": (S, "T05.edu.eda.eda_plot", "conditional"),
 "edu.other.teaching_plot": (S, "T05.edu.other.teaching_plot", "conditional"),
 "edu.other.amd_validation": ("UNCHANGED", "T05.edu.other.amd_validation", "retained NOT_AVAILABLE (reason re-recorded)"),
 "edu.other.screening": ("UNCHANGED", "T05.edu.other.screening", "retained"),
 "edu.other.stable": ("UNCHANGED", "T05.edu.other.stable", "retained"),
 "edu.other.r_console": ("UNCHANGED", "T05.edu.other.r_console", "retained (user's own code)"),
}
out = []
for f, s in zip(fin, snap):
    d, rs, note = M.get(f['id'], ("UNCHANGED", "", ""))
    for x in filter(None, rs.split(';')):
        assert x in routes, x
    out.append(dict(inherited_id=f['id'], capability=f['capability'], inherited_status=f['status'], v151_final_status=f['v151_status'],
                    v151_final_qualification_pending=f['qualification_pending'], snapshot_v151_status=s['v151_status'],
                    v16_disposition=d, v16_route_ids=rs, note=note))
w = csv.DictWriter(open(_R('docs', 'v1.6.0', 'binding', 'INHERITED_CROSSWALK.csv'), 'w', encoding='utf-8', newline=''), fieldnames=list(out[0]))
w.writeheader(); w.writerows(out)
print(len(out), collections.Counter(r['v16_disposition'] for r in out), collections.Counter(r['v151_final_status'] for r in out))
print([k for k in M if k not in {r['id'] for r in fin}])
print([r['inherited_id'] for r in out if r['v151_final_status'] == 'REVIEW_REQUIRED'])
