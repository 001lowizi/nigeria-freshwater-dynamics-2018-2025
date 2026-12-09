# Literature Gap Assessment

**Project:** Inland freshwater ecosystems across all Nigeria, 2018–2025.  
**Evidence base:** [Reviewed literature matrix](literature_matrix.md)
([CSV](literature_matrix.csv)) and provider documentation cited below.

The review is a targeted assessment of 22 records, including the five mandated
papers. Findings below come from the retrieved abstract or text of the cited paper.
An unstated detail in an abstract is treated as unknown. The gaps describe the
evidence identified in this corpus; they do not establish absence in the wider
literature.

## G1. National, annual Sentinel coverage across the full study window

Garba et al. (M1) used Sentinel-1 and Sentinel-2 to map southern Nigeria for a single
year, 2018. Akinyemi and Ifejika Speranza (M2) assessed national 30 m Landsat land-cover
change in two intervals ending in 2022. Li et al. (M4) mapped Africa over nine periods
ending in 2021. These are useful precedents with different geographies, time windows
or classes. The reviewed evidence did not identify an annual series of inland
freshwater extent and types for **all Nigeria in 2018–2025** using one Sentinel-based
methodology. That is the project's proposed contribution.

## G2. Validation for national change estimates

M1 reports a 900/600 training/validation split for the 2018 southern map, with an
area-disagreement estimate from comparing model runs. This is study-specific; it
does not estimate the uncertainty of national, year-to-year change. Tulbure et al.
(S4) describe probability sampling across dates in an Australian basin, and
Stehman (S5) explains design-based inference. Venter et al. (S3) recommend
error-adjusted area estimation, and Dong et al. (S6) demonstrate spatial stratification
in Beijing. For this project, plan independent, date-appropriate reference samples,
spatially held-out testing, and design-based estimates of map accuracy, class area and
uncertainty. No national accuracy target is inferred from regional results.

## G3. Pressure relationships at the study's scale

Sogno et al. (M3) analysed daily surface water and explanatory variables for selected
major African lakes/reservoirs during 2003–2020. M4 compared climate and wetland
time series at continental scale. Their scope and methods differ from an eight-year
national freshwater study. The relevant gap is how water extent and types in Nigeria
co-vary with hydroclimate and land-use indicators at compatible spatial and temporal
scales. The approved study will report **associations** with uncertainty, not causal
attribution.

## G4. JRC open-water comparison stops before the final study year

The [JRC release notes](https://global-surface-water.appspot.com/download) establish
that v1.4 Yearly History ends in 2021 and the v1.5 update through 2024 uses Landsat
Collection 2 for 2022–2024. **JRC has no corresponding 2025 annual observation.**
Use v1.5 for a separate 2018–2024 comparison, with the 2018–2021 and 2022–2024
epochs reported separately because of processing and co-registration differences.
The primary series applies the same Sentinel-based methodology in 2018–2025 without
any JRC splice or gap filling. See the [dataset catalogue](../datasets/dataset_availability_catalogue.md).

## G5. Comparison maps do not supply independent validation

[ESA WorldCover](https://esa-worldcover.org/en/data-access) provides two epochs
(2020 and 2021), produced with different algorithms. S3 found class-specific
agreement and accuracy differences among 2020 global products under different
reference samples. These sources support comparison at documented epochs and with
compatible classes. They do not supply independent, year-matched reference labels
for the whole series. Dynamic World remains a comparison product, not ground truth.

## G6. Separating patch configuration from area and mapping effects

M1 reported patch sizes for its 2018 regional map and higher uncertainty for small
patches. Hargis et al. (S7) found sensitivity of landscape metrics to patch size and
shape in simulated landscapes; Wang et al. (S8) found that many class-level metrics
co-vary with habitat amount. The study needs a consistent grid and patch definition
through time, plus checks that configuration metrics are interpretable separately
from changes in mapped area and detection. Patch clustering and loss alone do not
identify causes or ecological responses.

## G7. Ecological validation remains an evidence need

The retrieved evidence supports considering riparian land cover and other pressure
proxies. For example, Okeke et al. (S14) measured streambank change in one Nigerian
watershed. That is geomorphic evidence, not an independent national measure of
biodiversity or ecological condition. The review did not verify such a national
biotic reference for 2018–2025. M5 remains in the bibliography as a relevant title;
its abstract and full text were not retrieved, and no result or validation detail
is inferred from it.

## G8. Limits of the review

The matrix flags access for each study and distinguishes abstract evidence from
reviewed full text and bibliography-only records. The publication checks separate
first-online dates from issue years and flag the unresolved exact day for M5. The
corpus is suitable for establishing the readiness rationale and identifying design
requirements; broader claims of novelty or transferability would need broader
searches and the missing full texts.
