# Topic labels

The stories page groups every budget request, in every fiscal year, into one of the 50 topics in `pipeline/topics.py`. Each request takes its topic from `pipeline/topic_labels.csv`, which this folder produces. A request without a label falls back to the keyword rules in `topics.py`, and the build log counts those.

## The old rule

The keyword rules took a topic from the request's DCP category and, for catch-all categories such as "Other expense budget request for DPR", from words in its title and explanation. They went wrong when a category names something other than the ask. "Add NYPD parking facilities" requests for precinct lots landed in Traffic congestion and parking, and DOHMH education on nutrition and chronic disease landed in Food access.

## Method

`rubric.md` defines the 50 topics, how to decide between them and the close calls. It is the exact prompt the labelers received.

`prepare.py` reads every year's requests the way the stories build does, with the DCP category from the Register. It groups requests by board and explanation, as `label_committees/prepare_years.py` does, so a request resubmitted in several years is labeled once, from its newest year. FY2020 through FY2027 hold 29,428 requests with 16,872 distinct Label IDs, which reduce to 15,270 distinct request texts.

Claude Sonnet agents labeled the 15,270 texts in 306 chunks of 50, four chunks per agent. Each agent read `rubric.md` and its chunks and gave every record one topic, a confidence (high, medium or low) and a runner-up topic when the call was close. Explanations longer than 1,500 characters were cut.

`assemble.py` validates the output and writes `pipeline/topic_labels.csv`. It writes nothing if any record is missing, labeled twice or given a topic outside `topics.py`. Every Label ID that shares a text gets that text's label. Counted by request, 78% of the labels are high confidence, 21% medium and 2% low.

## Validation

A pilot on 200 texts compared a Sonnet labeler with a blind Opus labeler and settled three close calls in the rubric. Boardwalks and promenades along the water are Waterfront access and piers, bike paths are Bike lanes and shared mobility even in a park, and sidewalks lifted by tree roots are Street reconstruction and repair.

An Opus agent then labeled a fresh random sample of 200 texts without seeing the Sonnet labels. Half of them have FY2026 or FY2027 as their newest year (real titles) and half come from FY2020 to FY2025 (titles are category names). The sample skipped the pilot's texts. `validate.py` drew and scored it, and `validation.csv` holds each sampled text's three topics.

- The Sonnet labels matched the Opus labeler on 96 of the 100 recent texts and 93 of the 100 older ones, or 94% when each group is weighted by its share of all texts (35% recent).
- They matched all 147 labels the Opus labeler rated high confidence, and they matched the Opus topic or its runner-up on 198 of the 200.
- The keyword rules matched the Opus labeler on 81 recent and 85 older texts (84% weighted), and on 135 of the 147 high-confidence labels.
- The Opus labeler rated all 11 disagreements medium or low confidence. They include a security camera in a park (park maintenance or security cameras), a parking study (traffic safety or congestion) and an estuarium on a pier (waterfront or culture).

## What changed

Rebuilding the stories page with the labels changed only the topics. Of the 29,428 requests, 5,292 (18%) changed topic, between 16% and 19% in each year. The most common moves were between New parks and open space and Park repairs and upgrades (380 requests, mostly toward repairs), from Traffic and pedestrian safety to Street reconstruction and repair (245) and from Homelessness to Affordable housing (119).

In FY2027, Traffic and pedestrian safety fell from 247 requests to 190, Bike lanes and shared mobility rose from 23 to 42 and Bus service rose from 23 to 39.

## Judgment calls

The three close calls above could reasonably go the other way. Requests that share a board and an explanation also share a label. About 200 requests (0.7%) share an explanation with a different request from the same board in the same year, and the ones checked were duplicates or one ask filed with two agencies.

To change a call, edit `rubric.md` and relabel, or edit `topic_labels.csv` directly.

## Labeling new requests

1. Build the new year's request CSV as usual.
2. Run `prepare.py DATA_DIR WORK_DIR`. It skips requests that already have a label, reuses the label of a resubmitted request with the same board and explanation, and writes one record per new request text.
3. Label each chunk with `rubric.md`, reading and writing no more than 50 records at a time, and write each chunk's labels to `WORK_DIR/out/labels_NNN.json`.
4. Run `assemble.py WORK_DIR`, then rebuild with `python3 pipeline/build_stories.py`.
