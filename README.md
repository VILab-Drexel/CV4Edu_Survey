![Line drawing of a student’s geometry sketch, a classroom, an athlete’s pose, a neural network and a feedback note, joined by a gold line.](assets/banner.svg)

# CV4Edu: Computer Vision for Education

CV4Edu is a curated collection of papers, datasets, benchmarks, models, and tools for computer vision in education. It covers visual understanding, multimodal reasoning, assessment, tutoring, content generation, accessibility, and human learning.

The collection builds on our survey, [Computer Vision for Education in the Era of Multimodal Foundation Models](https://arxiv.org/abs/2612.49915), and follows new research across computer vision, AI, and education.

**[Paper](https://arxiv.org/abs/2612.49915)** · **[Project page](https://vilab-group.com/project/cv4edu/)** · **[Research dataset](https://doi.org/10.5281/zenodo.25844234)** (restricted access) · **[Interactive explorer](https://vilab-drexel.github.io/CV4Edu_Survey/)**

[Topics](topics/index.md) · [Years](years/index.md) · [Datasets](resources/datasets.md) · [Benchmarks](resources/benchmarks.md) · [Tools](resources/tools.md) · [Evidence guide](evidence/README.md) · [Suggest a paper](CONTRIBUTING.md)

<!-- build:counts -->
**347 papers** · **8 tools and guides** · last addition 2027-01-01
<!-- /build:counts -->

<a id="reading-paths"></a>

## Start with a question

**Can a tutor see the learner’s mistake?** Read [DrawEduMath](https://doi.org/10.18653/v1/2025.naacl-long.352), then [The Aftermath of DrawEduMath](https://doi.org/10.18653/v1/2026.bea-1.5). Which visual details separate a student’s work from a correct solution?

**Does detecting difficulty tell us when to help?** Compare [gaze-based detection of mind wandering](https://doi.org/10.1007/s11257-019-09228-5) with [Breaking out of the Lab](https://doi.org/10.1145/3411764.3445269), which used detection to time help. Accurate prediction does not establish when help improves learning.

**Who can use a diagram description?** Read the [W3C guidance on complex images](https://www.w3.org/WAI/tutorials/images/complex/) with [Sightation Counts](https://doi.org/10.18653/v1/2025.acl-long.1338). Whose judgment is measured, and for which learner task?

[More reading paths and experiments to try](survey/reading-paths.md)

<!-- build:featured -->
## Recently added

- [OpenGradeBench: A Teacher-Rubric Benchmark for Multimodal Open-Ended Response Grading](<https://arxiv.org/abs/2612.46110>) • 2026  
  [![Assessment](assets/tags/topic-assessment.svg)](topics/assessment.md) [![Student work](assets/tags/topic-student-work.svg)](topics/student-work.md) [![Benchmark](assets/tags/kind-benchmark.svg)](resources/benchmarks.md)
- [Design and Evaluation of an On-Premises Verifiable AI Feedback System for Handwritten College English Writing](<https://arxiv.org/abs/2612.40355>) • 2026  
  [![Assessment](assets/tags/topic-assessment.svg)](topics/assessment.md) [![Student work](assets/tags/topic-student-work.svg)](topics/student-work.md) [![Tutoring](assets/tags/topic-tutoring.svg)](topics/tutoring.md) [Code](<https://github.com/BaorongHuang-AI/papergrad>)
- [Do Video-LLMs Write Good Lecture Summaries? Measuring What They Keep of Speech and Screen](<https://arxiv.org/abs/2612.40574>) (AVLecSumm) • 2026  
  [![Content](assets/tags/topic-content-understanding.svg)](topics/content-understanding.md) [![Benchmark](assets/tags/kind-benchmark.svg)](resources/benchmarks.md)
- [Evaluating video-native frontier models for surgical skill assessment from suturing videos](<https://doi.org/10.21203/rs.3.rs-12232165/v1>) • Research Square preprint • 2026  
  [![Skills](assets/tags/topic-embodied-skills.svg)](topics/embodied-skills.md) [![Assessment](assets/tags/topic-assessment.svg)](topics/assessment.md)
- [Hybrid AI Platform for Automated Grading of Handwritten Mathematical Solutions](<https://arxiv.org/abs/2612.37190>) • 2026  
  [![Assessment](assets/tags/topic-assessment.svg)](topics/assessment.md) [![Student work](assets/tags/topic-student-work.svg)](topics/student-work.md)
<!-- /build:featured -->

<a id="datasets-and-benchmarks"></a>

## Browse the collection

<!-- build:topics -->
| | |
|---|---|
| **Observe learning** | [Classroom understanding](topics/classroom-interaction.md) (60) · [Learner attention and engagement](topics/learner-attention.md) (43) · [Student work understanding](topics/student-work.md) (58) · [Embodied and procedural skills](topics/embodied-skills.md) (86) |
| **Assess and support** | [Assessment and grading](topics/assessment.md) (99) · [Tutoring and feedback](topics/tutoring.md) (36) · [Teacher support and professional learning](topics/teacher-support.md) (12) |
| **Create and access materials** | [Educational content understanding](topics/content-understanding.md) (27) · [Educational content generation](topics/content-generation.md) (29) · [Accessibility and inclusive learning](topics/accessibility.md) (25) |
| **Extend learning environments** | [Immersive and informal learning](topics/immersive-learning.md) (10) · [Teaching computer vision and AI](topics/teaching-vision.md) (1) · [Responsible and equitable vision](topics/governance.md) (17) |
| **Read across topics** | [Field overviews](topics/overview.md) (7) |
| **General computer vision** | [Foundational models and enabling benchmarks](topics/enabling.md) (12) |

Topic counts include papers, tools and guides. An entry may appear under several topics, and collection totals count each entry once.

**By year:** [2027 editions](years/2027.md) (1) · [2026](years/2026.md) (90) · [2025](years/2025.md) (84) · [2024](years/2024.md) (56) · [All years](years/index.md)  
Conference papers use the year of the event, journal papers the year of the volume, and preprints the year of first release.
<!-- /build:topics -->

**By resource:** [Datasets](resources/datasets.md) · [Benchmarks](resources/benchmarks.md) · [Tools](resources/tools.md) · [Guides](resources/guides.md) · [Surveys](resources/surveys.md)

<a id="explorer"></a>

**[Interactive explorer](https://vilab-drexel.github.io/CV4Edu_Survey/):** search and filter by topic, year, type and evidence. To use it offline, download [the explorer file](docs/index.html).

## What did the study test?

![Three questions for educational vision. Capability asks what the model can do. Validity asks what its output justifies. Learning asks what the learner can do later.](assets/questions.svg)

Evidence tags identify the type of evaluation a study ran, whatever it found. *Breaking out of the Lab* has an **L** tag because it tested learners right away and three weeks later. Its immediate multiple-choice test showed no significant difference between conditions. [See the tests and studies](evidence/README.md)

<!-- build:tagged -->
Evidence tags cover 42 studies from the survey’s evidence map. Entries without a tag have not been classified here.
<!-- /build:tagged -->

<a id="paper-map"></a>

## Survey snapshot

Our survey maps 308 studies by seven contexts and seven functions of vision. [Open the clickable map](survey/README.md#paper-map). The map stays fixed while this collection grows.

## Contribute

We welcome relevant papers, datasets, benchmarks, and tools. Editors check the source and relevance of each suggestion before adding it. [Suggest a resource or report a correction](CONTRIBUTING.md).

## Citation

Cite the original papers for their results and the survey for its synthesis.

> Yixuan Shen, Peng He, Tianlong Chen, Kaidi Xu, Bodong Chen, and Feng Liu. Computer Vision for Education in the Era of Multimodal Foundation Models. [arXiv:2612.49915](https://arxiv.org/abs/2612.49915), 2026. [BibTeX](CITATION.bib)

For the archived data, cite [version 1.0.0](https://doi.org/10.5281/zenodo.25844234) or [all versions](https://doi.org/10.5281/zenodo.25844233). For this changing list, press <kbd>y</kbd> on the GitHub page to get a permanent link, and add your access date.

[License](LICENSE)
