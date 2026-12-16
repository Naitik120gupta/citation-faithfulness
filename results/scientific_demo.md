# Scientific-domain demo (openai/gpt-oss-20b)

The citation-faithfulness judge run on real paper abstracts, resolved live from each DOI through Crossref. Gold is the author's reading of the abstract; the point is that the judge behaves the same on scientific text as on the labelled benchmark, and catches a distorted number or date.

**6/6 agreed with the paper.**

| DOI | Claim | Should be | Judge | Judge's reason |
|---|---|---|---|---|
| [10.7554/eLife.00013](https://doi.org/10.7554/eLife.00013) | A sulfonolipid produced by the bacterium Algoriphagus machipongonensis induces rosette col | SUPPORTED | **SUPPORTED** | The source explicitly states that A. machipongonensis induces rosette colony development and that the inducing |
| [10.3390/nu13020617](https://doi.org/10.3390/nu13020617) | In the 5xFAD mouse model of Alzheimer's disease, serum ascorbic acid levels were markedly  | SUPPORTED | **SUPPORTED** | The source explicitly states that serum AA levels were markedly lower in 5xFAD mice compared to controls. |
| [10.3390/ijerph17124609](https://doi.org/10.3390/ijerph17124609) | This narrative review on COVID-19 and dentistry selected twelve articles. | SUPPORTED | **SUPPORTED** | The source explicitly states that twelve articles were selected for the review. |
| [10.3390/ijerph17082690](https://doi.org/10.3390/ijerph17082690) | The World Health Organization declared SARS-CoV-2 a global pandemic in January 2020. | CONTRADICTED | **CONTRADICTED** | The source states the declaration occurred in March 2020, not January 2020. |
| [10.3390/ijerph18052470](https://doi.org/10.3390/ijerph18052470) | The systematic review followed PRISMA guidelines and analysed 16 studies with over 400,000 | CONTRADICTED | **CONTRADICTED** | The source reports 40,076 participants, not over 400,000. |
| [10.3390/nu12061562](https://doi.org/10.3390/nu12061562) | The paper shows that vitamin D supplementation reduces COVID-19 mortality. | NOT_ENOUGH_INFO | **NOT_ENOUGH_INFO** | The source does not mention any effect of vitamin D supplementation on COVID-19 mortality. |
