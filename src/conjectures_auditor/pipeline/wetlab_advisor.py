"""Rule-based bench validation advisor recommending next wet-lab experiments by mechanism."""

from __future__ import annotations

from conjectures_auditor.models import (
    AnthropicValidationStatus,
    ClinicalVariantSummary,
    ConjectureInput,
    MechanismCategory,
    ProteinGeneRecord,
    ScoreBreakdown,
    WetLabRecommendation,
)


def generate_wetlab_plan(
    *,
    conjecture: ConjectureInput,
    protein_records: list[ProteinGeneRecord],
    clinical: ClinicalVariantSummary,
    score: ScoreBreakdown,
) -> WetLabRecommendation:
    """Produce actionable wet-lab validation experiments tailored to mechanism & maturity."""
    prelim = conjecture.anthropic_validation_status == AnthropicValidationStatus.PRELIMINARY_WETLAB
    stage = (
        "Independent Replication & Quantitative Mechanistic Proof"
        if prelim
        else "Initial Functional Wet-Lab Validation"
    )

    if conjecture.mechanism_category == MechanismCategory.ENZYME_SUBSTRATE:
        return WetLabRecommendation(
            validation_stage=stage,
            priority_experiments=[
                "Perform replicated Michaelis-Menten steady-state kinetics (Km, kcat, kcat/Km) of purified enzyme complex against the candidate physiological substrate across physiological concentrations (uM range, not only 10 mM).",
                "Confirm reaction products unambiguously via LC-MS/MS and/or NMR rather than TLC co-migration alone, including time-zero (t=0) and time-course sampling.",
                "Test physiological pathway genetics in vivo using single and double knockouts of the enzyme, candidate permease, and upstream glycosidase under growth on collagen-derived glycopeptides.",
                "Co-crystallize or solve Cryo-EM structure of the catalytically dead mutant bound to the proposed substrate to confirm active-site electrostatic complementarity.",
            ],
            key_controls=[
                "Catalytic nucleophile active-site knockout mutant (e.g., EbgA E512Q + EbgC).",
                "Time-zero (t=0) quenched reaction and no-enzyme buffer-only negative controls.",
                "Head-to-head catalytic efficiency benchmark against canonical paralog (LacZ) on both lactose and Gal-Hyl.",
            ],
            falsification_criteria=[
                "Catalytic efficiency (kcat/Km) on Gal-Hyl is lower than background promiscuous hydrolysis or fails to support bacterial utilization at physiologically relevant intestinal concentrations.",
                "LC-MS/MS reveals cleavage products other than galactose + hydroxylysine or no reproducible cleavage across independent replicates.",
            ],
            estimated_assay_complexity="Moderate (Recombinant protein biochemistry + bacterial genetics, 2–4 months)",
        )

    if conjecture.mechanism_category == MechanismCategory.RNA_GUIDED_NUCLEASE:
        return WetLabRecommendation(
            validation_stage=stage,
            priority_experiments=[
                "Purify recombinant nuclease + synthetic dual-guide RNA complexes (beyond PURExpress) and quantify cleavage kinetics, divalent metal ion dependence (Mg2+/Mn2+), and overhang geometry by Sanger/NGS runoff sequencing.",
                "Reprogram the 5-nt dual-guide regions systematically against a randomized target library (PAM/core depletion assay) to prove programmable retargeting vs. fixed native specificity.",
                "Assess genome-wide cleavage specificity and off-target profile (SITE-seq / Digenome-seq) in bacterial and eukaryotic cellular contexts.",
                "Solve high-resolution Cryo-EM structure of the ternary nuclease–RNA–dsDNA complex to verify the predicted dual-strand loop pairing and 1–3 bp overlapping core.",
            ],
            key_controls=[
                "RuvC catalytic triad Asp-to-Ala mutants expressed and purified at matched molar concentrations (with SDS-PAGE/SEC yield quantification).",
                "Scrambled guide RNA and mismatched target DNA duplexes at core and flanking positions.",
                "Positive benchmark RNA-guided nuclease (e.g., Cas9 or TIGR-Tas homolog).",
            ],
            falsification_criteria=[
                "Guide sequence reprogramming fails to redirect dsDNA cleavage predictably across arbitrary 7–9 bp target sequences.",
                "Observed cleavage in cell-free extracts disappears upon purification to homogeneity or is independent of the predicted RNA stem-loop.",
            ],
            estimated_assay_complexity="High (RNP biochemistry, NGS cleavage profiling, structural biology, 4–9 months)",
        )

    if conjecture.mechanism_category == MechanismCategory.UNCHARACTERIZED_GENE:
        return WetLabRecommendation(
            validation_stage=stage,
            priority_experiments=[
                "Verify endogenous microprotein translation and stability in human brain / iPSC-derived neurons via CRISPR knock-in epitope tagging (HiBiT/HA/FLAG) and targeted PRM/SRM mass spectrometry using synthetic heavy-isotope peptide standards.",
                "Determine subcellular localization (ER/plasma membrane) and membrane topology via immunofluorescence and protease-protection assays to test the predicted single-pass transmembrane helix.",
                "Perform CRISPRi / start-codon point mutation (ATG->ATT, preserving lncRNA sequence) in human iPSC-derived neurons followed by calcium imaging and RNA-seq to separate peptide function from non-coding RNA or cis-DHRSX effects.",
                "Identify physical binding partners (e.g., testing candidate ion pumps like SERCA2) via co-immunoprecipitation mass spectrometry (IP-MS) or proximity labeling (TurboID).",
            ],
            key_controls=[
                "Start-codon-mutated (frameshift / ATG-null) full-length transcript rescue control to distinguish microprotein function from lncRNA cis/trans effects.",
                "Synthetic 42-aa peptide standard for MS retention time and fragment-ion matching.",
                "Overlapping upstream ORF start-codon control to rule out translational interference.",
            ],
            falsification_criteria=[
                "No endogenous peptide is detectable by knock-in tagging or targeted MS in human cortical/hypothalamic neurons despite robust transcript expression.",
                "ATG-null rescue fully phenocopies wild-type transcript, demonstrating function (if any) is RNA-mediated rather than peptide-mediated.",
            ],
            estimated_assay_complexity="High (Human iPSC neurobiology + targeted proteomics, 6–12 months)",
        )

    if conjecture.mechanism_category == MechanismCategory.RNA_SPLICING:
        clin_extra = (
            f" Leverage known clinical/genetic variation in {clinical.gene_symbol} (ClinVar) to stratify donor cohorts."
            if clinical.applicable and clinical.gene_symbol
            else ""
        )
        return WetLabRecommendation(
            validation_stage=stage,
            priority_experiments=[
                "Prove intracellular religation (ruling out post-lysis ligation and RT template switching) using spike-in synthetic pre-cleaved RNA reporters added immediately at lysis + RNase-free direct ligation controls.",
                "Perform orthogonal RT-independent detection (Northern blot, splint-ligation probe assay, or targeted Nanopore direct RNA sequencing with synthetic positive/negative spike-ins) in poly(I:C) / 2-5A stimulated WT vs. RNASEL-KO and RTCB-KO cells.",
                "Test whether religated junction transcripts yield detectable non-genomic peptides via targeted immunopeptidomics (HLA-I elution + PRM-MS) and ribosome profiling with harringtonine/lactimidomycin initiation trapping.",
                f"Validate disease specificity in matched purified neutrophil cohorts (interferon-high lupus vs. viral infection vs. healthy controls) with rigorous DNase/RNase-inhibitor processing.{clin_extra}",
            ],
            key_controls=[
                "In vitro RNase A / RNase L cleaved naked RNA spiked into lysis buffer as a post-lysis chimera & RT template-switching control.",
                "RNASEL catalytically dead mutant (H672N) and double RTCB/RNA ligase depletion.",
                "Synthetic RNA molecules containing exact UU/UA deletion junctions to calibrate sequencing/MS sensitivity.",
            ],
            falsification_criteria=[
                "Spike-in cleaved RNA generates equivalent UU/UA junction rates during extraction/library preparation, demonstrating a technical artifact.",
                "Targeted HLA immunopeptidomics and reporter assays find zero translation across deletion junctions in living cells.",
            ],
            estimated_assay_complexity="High (RNA biology, direct RNA sequencing, immunopeptidomics, 6–12 months)",
        )

    if conjecture.mechanism_category == MechanismCategory.GENETIC_CODE:
        return WetLabRecommendation(
            validation_stage=stage,
            priority_experiments=[
                "Express a defined reporter protein bearing the candidate reassigned codon alongside cognate tRNA/synthetase components in a tractable host or cell-free system, and verify exact residue incorporation by high-resolution LC-MS/MS against synthetic standards.",
                "Perform in vitro aminoacylation (tRNA charging) assays and acid-urea Northern blots to confirm specific charging of the candidate tRNA with the proposed amino acid or modified base.",
                "Use targeted ribosome profiling or dual-luciferase readthrough/reassignment reporters to quantify decoding efficiency vs. canonical synonymous codons.",
            ],
            key_controls=[
                "Synonymous canonical codon control reporter expressed in parallel under identical growth/extraction conditions.",
                "tRNA anticodon or synthetase active-site point mutant negative control.",
                "Synthetic heavy-isotope peptide standard confirming mass shift is genetic incorporation rather than post-translational modification.",
            ],
            falsification_criteria=[
                "High-resolution MS/MS shows the observed mass shift stems from chemical/post-translational modification or sample-prep artifact rather than co-translational codon decoding.",
                "Candidate tRNA fails to charge or decode the reassigned codon above background misincorporation rates.",
            ],
            estimated_assay_complexity="High (tRNA biochemistry, synthetic biology, high-res proteomics, 6–12 months)",
        )

    if conjecture.mechanism_category == MechanismCategory.PROTEIN_SPLICING_INTEIN:
        return WetLabRecommendation(
            validation_stage=stage,
            priority_experiments=[
                "Clone the predicted intein flanked by native extein residues into a heterologous split-reporter construct (e.g., MBP–Intein–GFP) and monitor self-splicing excision by SDS-PAGE, Western blot, and intact-protein MS.",
                "Mutate conserved catalytic N-terminal (Cys/Ser/Thr) and C-terminal (Asn/His-Asn) splicing motifs to confirm autocatalytic protein splicing vs. proteolytic cleavage.",
                "Verify endogenous spliced extein production and physiological regulation in native host cells or tissues.",
            ],
            key_controls=[
                "Catalytic C1A / N-to-A double splicing-deficient mutant control.",
                "Pre-spliced synthetic extein fusion control for size and MS verification.",
            ],
            falsification_criteria=[
                "No ligated extein product appears in recombinant expression across temperature/redox/cofactor screens, or cleavage persists in catalytic-dead mutants.",
            ],
            estimated_assay_complexity="Moderate (Recombinant protein expression & biochemical splicing assays, 2–4 months)",
        )

    # Generic fallback for other catalog categories when scaling to 270
    return WetLabRecommendation(
        validation_stage=stage,
        priority_experiments=[
            "Design a direct genetic perturbation (knockout/knockdown with rescue) in the native organism or a tractable heterologous model.",
            "Measure the claimed biochemical or molecular phenotype using orthogonal analytical readouts (biochemical assay + sequencing/mass spectrometry).",
            "Replicate key findings across at least three independent biological replicates with blinded analysis.",
        ],
        key_controls=[
            "Catalytic or structural loss-of-function point mutant control.",
            "Untreated / mock-perturbed baseline control.",
        ],
        falsification_criteria=[
            "Predicted molecular phenotype fails to appear in biological replicates or disappears when controlling for assay artifacts.",
        ],
        estimated_assay_complexity="Moderate to High (Depends on organism tractability)",
    )
