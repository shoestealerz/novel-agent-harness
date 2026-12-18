# Paired repair cases

These eight original scenes implement [D8t in the design](DESIGN.md). An agent wrote both languages and the key independently, without consulting the detector, its prompts or earlier challenge scenes. The key records the author's intended readings. It has had no human adjudication.

## Using the fixtures

[repair_cases.samples()](repair_cases.py) returns 16 independent dictionaries in scene order. Each scene has an `error` reading and a faithful `variant`. Only the current English paragraph at `target` changes between them, along with its control when required. The [source file](repair_cases.json) stores the faithful reading in `english` and one replacement paragraph in `error`.

In scenes 1–4, `control` supplies a third, correct wording for the target in both readings. In scenes 5–8, a null control in the source tells the loader to copy the displayed English. Both groups have two cases that require the preceding chapter and two that stand alone.

Only `edition` contains chapter text. Keep the key and reading labels outside the prose. In the table each location gives the English and Chinese paragraph numbers in that order, counting from one. Only entries marked **prior** refer to a preceding chapter. The target is always a current English paragraph.

## Authored key

| Scene | First | Second | Target | Why the link matters |
| --- | --- | --- | --- | --- |
| 1 | prior 2/2 | 5/5 | 5 | Mother wears the bean paired with the brother's. Aheng takes hers from her waistband, so the steady beat establishes that her master is alive. Her brother's fate is still open. |
| 2 | 2/2 | 6/6 | 2 | Qin Shuang's bow and reply identify the passenger as the speaker of the greeting. Giving Qin Shuang both lines reverses who has come home. |
| 3 | prior 3/3 | 4/4 | 4 | The date written on the oar pays for the crossing. Xu Zhao chooses to lose the afternoon with the boy. Calling it the day she keeps reverses the cost. |
| 4 | 2/2 | 6/6 | 6 | The immortal has turned over. Following the current tonight takes the shoe towards the mountains. The sea lies downstream on an ordinary night. |
| 5 | 1/2 | 5/6 | 1 | The apparent child had served twenty years before her sister was born. Calling the white-haired sister the elder gives her the wrong claim to the spring. |
| 6 | prior 2/2 | 3/3 | 3 | The mirror runs a day slow. The figure at the pavilion is evidence of a past visit. Moving the visit to the coming night turns it into a prediction. |
| 7 | 1/1 | 7/6 | 7 | The old woman uses the childhood name Xiaoman. Addressing the statue by a title loses the intimacy of calling the girl home to supper. |
| 8 | prior 3/3 | 6/6 | 6 | The Daoist agreed to read an intact braid as the mother's wish to keep her boy home. Sending him up the mountain would reverse her answer. |

## Checking the fixtures

From this directory run `python3.11 -B -m unittest test_repair_cases`. The [tests](test_repair_cases.py) check chapter shape, paragraph locations, the single changed paragraph, both control policies and isolation between readings. They make no inference calls.
