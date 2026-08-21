# ProteinDJ research context

## Citation

Silke D, Iskander J, Pan J, Thompson AP, Papenfuss AT, Lucet IS, Hardy JM.
ProteinDJ: A high-performance and modular protein design pipeline. Protein
Science. 2026;35(2):e70464. DOI: 10.1002/pro.70464. PMID: 41562285. PMCID:
PMC12820799.

Article: https://doi.org/10.1002/pro.70464

## Scope

The paper describes ProteinDJ as an HPC-oriented, modular workflow for de novo
protein and binder design. It frames design as a large search-and-validation
problem: successful computational binder generation can be uncommon, so useful
campaigns may require many designs and substantial GPU time.

The workflow combines fold generation, sequence design, structure prediction,
and structural/interface analysis. The implementations discussed include
RFdiffusion or BindCraft for fold generation, ProteinMPNN or Full-Atom MPNN for
sequence design, and AlphaFold2 or Boltz-2 for prediction and validation.

## Practical interpretation

- Treat generated designs as candidates for validation, not guaranteed binders.
- Use staged filtering and prediction to spend experimental effort on a smaller
  set of candidates, while recognizing that prediction scores are imperfect.
- HPC parallelism and reproducible workflow execution matter because design
  campaigns can involve many stochastic trials.
- This article provides research context; it does not change which modes or
  parameters the local kod-proteindesign form exposes.
