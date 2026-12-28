![Dental Location Explorer — South Korea. The map compares three fictional sites before and after new housing near C.](docs/images/cover.svg)

<p align="center">
  <a href="https://github.com/yhryu0409/dental-location-explorer/releases/download/v0.2.0/site-lab.html"><strong>Download the interactive demo ↓</strong></a>
  &nbsp; · &nbsp; <a href="docs/README.ko.md">한국어</a>
  &nbsp; · &nbsp; <a href="docs/methods.md">Model &amp; validation</a>
  &nbsp; · &nbsp; <a href="tools/location_explorer/README.md">National map</a>
</p>

**Where would a new dental practice draw its patients from?** Two sites can sit a few blocks apart, serve many of the same neighborhoods and face different competition. Dental Location Explorer compares potential openings in South Korea by tracing residential demand to commercial areas and the dentists who serve them.

## One housing development changes the ranking

Open [`site-lab.html`](https://github.com/yhryu0409/dental-location-explorer/releases/download/v0.2.0/site-lab.html) in a browser. The map, model outputs and English and Korean controls travel together in one offline file. No setup or API keys.

Select **C · East Bank** and switch on **+6,000 near C**. Central Station starts with the largest share. Housing near East Bank pushes it from third to first, even with the same nine existing clinics.

| One new dentist | Baseline | With new housing | Rank |
| :--- | ---: | ---: | :---: |
| A · West Park | 2,364 | 2,373 | 2 → 3 |
| B · Central Station | **2,407** | 2,459 | 1 → 2 |
| C · East Bank | 1,979 | **2,798** | 3 → 1 |

Now switch to **three dentists**. At East Bank the team’s share rises to 6,204, or **2,068 per dentist**. The extra capacity changes the competition for the same residents.

Each score is a modeled **resident-equivalent**. Each row assumes a separate opening. Adding rows would count some demand twice. The model does not forecast visits, revenue or profitability.

## From a neighborhood to a national comparison

The December 20, 2026 research run evaluated **14,407 sites** across **10,401 market groups** using **2,730,954 residential points**. The figures on the left of the cover describe that run. The illustrated city and all demo inputs are synthetic. National records, rankings and precomputed matrices stay outside this repository.

| Question | Implementation |
| :--- | :--- |
| Do two nearby shopping streets compete for the same residents? | [Group adjacent markets](tools/location_explorer/comparison_groups.py) using distinct nearby buildings and limits on the combined footprint. |
| Does the result depend on the market boundary? | [Compare two estimates](tools/location_explorer/entry_scenarios.py) that allocate demand by commercial area and by distance from each residential point. |
| What changes when a team opens? | [Recompute supply shares](tools/location_explorer/expanded.py) and compare the entrant with the existing dentist distribution. |
| What if a refresh fails? | [Replay stored responses](src/dental_market/pipeline.py) and [verify a release](src/dental_market/release.py) before readers switch to it. |

[Read the worked example and model limits](docs/methods.md) · [Inspect the national map and snapshot requirements](tools/location_explorer/README.md)

## Reproduce the public examples

```sh
git clone https://github.com/yhryu0409/dental-location-explorer.git
cd dental-location-explorer
```

Open `docs/site-lab.html` directly. Two additional examples run on Python 3.9+ with the standard library.

```sh
python3 tools/run_population_demand_demo.py
python3 tools/run_m1_gate.py
```

The first command builds a separate regional report. Change the attraction of `demo_hub` to redistribute 14,000 residents across three markets and an outside option. The second checks collection, replay and recovery from a failed refresh using fictional facilities.

<details>
<summary><strong>Rebuild the map graphic, verify the HTML and run every public test</strong></summary>

Use Python 3.11 and Node.js 22 to match CI. Run from the repository root in a virtual environment.

```sh
python3 -m pip install -r requirements-test.lock -r tools/location_explorer/requirements.txt
python3 tools/site_lab/build.py --check
python3 -m pytest -q
python3 -m unittest discover -s tools/location_explorer -p 'test_*.py'
node --test tools/location_explorer/test_*.js tools/site_lab/test_*.js
```

Run `python3 tools/site_lab/build.py` after changing the [fixture or template](tools/site_lab) to regenerate both files. Checks requiring national snapshots skip on a public checkout.

</details>

[![Verify demos and tests](https://github.com/yhryu0409/dental-location-explorer/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/yhryu0409/dental-location-explorer/actions/workflows/verify.yml)
