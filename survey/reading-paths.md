# Reading paths and research questions

[Home](../README.md) · [Survey map](README.md) · [Browse by topic](../topics/index.md)

Each path puts a few papers from the survey side by side and ends with a question to work on.

## 01 · Can a model preserve a student's mistake?

Start with [DrawEduMath](https://doi.org/10.18653/v1/2025.naacl-long.352), then read the [error analysis](https://doi.org/10.18653/v1/2026.bea-1.5) alongside [SketchMind](https://doi.org/10.52202/085713-2774). Track one wrong answer through description and scoring. Which details must a representation preserve for a teacher to distinguish two paths to that answer?

## 02 · Does seeing the learner change the value of a hint?

Compare [gaze-triggered tutoring](https://doi.org/10.1145/3411764.3445269) with [basketball coaching](https://doi.org/10.1016/j.isci.2026.117915). The first study varied the signal used to time help. The second compared complete training systems. Which comparison lets you isolate the contribution of a visual cue?

## 03 · Who can judge a diagram description?

In [Sightation Counts](https://doi.org/10.18653/v1/2025.acl-long.1338), the panels differed in their access to the diagrams as well as their visual status. Design a test in which readers reconstruct a specific relationship from the description alone.

## 04 · What can classroom video tell us about teaching?

Read [activity recognition](https://doi.org/10.1109/wacv61042.2026.00658), [TeachObs](https://arxiv.org/abs/2605.30673) and [ClassMind](https://arxiv.org/abs/2509.18020) together. Identify the unit of observation in each study. What additional evidence would support a judgment about instructional practice?

## 05 · Where does unequal review burden begin?

Use [the proctoring study](https://doi.org/10.3389/feduc.2022.881449) to trace the path from face detection to a decision to review a recording. Which disparities can be measured before a reviewer sees the video?

## Datasets to start with

Selected starting points link to the papers describing each resource. Consult the providers for access conditions.

| Resource | What to examine |
|---|---|
| [SCB-Dataset](https://arxiv.org/abs/2304.02488) | Which student and teacher behaviors are visible in a classroom image? |
| [DrawEduMath](https://doi.org/10.18653/v1/2025.naacl-long.352) | What information do expert annotations preserve about handwritten reasoning? |
| [CaptainCook4D](https://doi.org/10.52202/079017-4307) | Can a system localize a procedural error within an activity? |
| [EgoExoLearn](https://doi.org/10.1109/cvpr52733.2024.02084) | How can a learner’s view be aligned with an external demonstration? |
| [Sightation Counts](https://doi.org/10.18653/v1/2025.acl-long.1338) | Whose judgments shape the reference descriptions? |
| [MMTutorBench](https://doi.org/10.18653/v1/2026.acl-long.1068) | Can a coherent hint disclose too much of the solution? |

## Experiments to try

These comparisons are proposals adapted from the survey’s research agenda. They are not results.

| Question | Proposed comparison | What to report |
|---|---|---|
| Does a reasoning graph help a grader apply a rubric? | Give the same grader the same verified facts as text and as a graph. | Errors by rubric criterion and differences across response formats. |
| Does a visual cue improve intervention timing? | Compare gaze-based timing with a control policy that gives the same type of hint at a similar rate. | Hint exposure, delayed performance and transfer to new items. |
| Can selective automation reduce review burden? | Compare policies at matched error rates on complete submissions. | Review time, delays and errors before and after review by learner group. |

For independent assessment, withhold hints that supply the reasoning being tested. Preserve accessibility accommodations that provide access to the task.
