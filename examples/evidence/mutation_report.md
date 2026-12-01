# Mutation testing of the validation gate

- Samples mutated: **120**
- Label mutants (wrong reference answer injected): 120 -> **100.0% rejected**
- Image mutants (picture edited so the true answer changes, old label kept): 98 -> **100.0% rejected** (verifier refused 0)
- Verifier fidelity on mutants (its answer equals the NEW ground truth): **100.0%**
- Equivalent mutants excluded (edit did not change the answer): 911

| family | label mutants killed | image mutants killed | image mutants |
|---|---|---|---|
| bars | 100.0% | 100.0% | 30 |
| lines | 100.0% | 100.0% | 27 |
| pies | 100.0% | 100.0% | 18 |
| shapes | 100.0% | 100.0% | 23 |
