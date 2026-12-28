[← Project](../README.md)　·　[한국어](README.ko.md)　·　[Download Site Lab](https://github.com/yhryu0409/dental-location-explorer/releases/download/v0.2.0/site-lab.html)

# How much demand reaches one new dentist?

Start with 3,000 residents. Suppose 25% of their demand falls outside the modeled markets. Two incumbent dentists divide the remaining 2,250 resident-equivalents equally. If a third dentist opens with identical reach, the entrant receives **750**. If three dentists open together, their combined share becomes **1,350**, or **450 each**.

This is the [one-market test](../tools/location_explorer/test_entry_scenarios.py). In a city, each dentist reaches multiple neighborhoods with different weights. The same rule applies separately at every origin or market.

## 1. Build the geography

[Site Lab](../tools/site_lab/build.py) generates a fictional city with 1,261 residential points, six market areas, nine practices and three candidate addresses. Distances use eight meters per drawing unit. The river and roads are visual landmarks only.

Each residential point divides its population among markets using their attraction and distance. An outside option with weight one takes the remaining share. Let $A_{ij}$ be the fraction of origin $i$ assigned to market $j$. The retained fraction is $r_i = \sum_j A_{ij}$.

For the national comparison, [adjacent market footprints](../tools/location_explorer/comparison_groups.py) share one pool when at least two distinct sites on each side are within 100 m of the other side. Every pair of centers in the resulting group must be within 300 m and the bounding-box diagonal must stay within 600 m. These constraints keep a chain of small overlaps from merging an entire corridor. The miniature city starts with six already defined pools.

## 2. Compute capacity and entry shares

At distance $d$ in meters, [the proximity weight](../tools/location_explorer/server.py) is

$$
K(d) = e^{-d/750} \max\left(1 - (d/3000)^2,\,0\right).
$$

For each practice, divide its vector of weights by the sum of those weights times baseline residential populations. This fixes the total capacity of one dentist. For the market view, multiply those normalized weights by the baseline population allocated from each point to each market.

At either level, let $w$ be the candidate’s weight per dentist, $S$ the sum of existing weights multiplied by staff counts, and $h$ the incoming headcount. The [team share](../tools/location_explorer/destination_wide.py) is

$$
f(h) = \frac{h w}{S + h w}.
$$

A candidate with zero reach gets zero. With positive reach and no existing supply, the team gets the full modeled share. Adding dentists increases or preserves the team total while the per-dentist share decreases or stays flat.

## 3. Compare two ways to allocate local demand

[The scenario engine](../tools/location_explorer/entry_scenarios.py) computes two totals. The 80/20 split and the equal weighting below are scenario assumptions.

| View | Local component | Destination component |
| :--- | :--- | :--- |
| Pooled markets | Allocate 80% of the population through $A$, then apply market shares. | Apply market shares to fixed destination demand. |
| Direct distance | At each origin apply origin shares to 80% of its retained population. | Use the same destination demand and market shares. |

The score per dentist is the mean of the two team totals divided by $h$. Both totals already include destination demand, so averaging counts that component once. A large gap between the totals is a reason to inspect the market boundary.

In the baseline, destination demand equals 20% of retained population. The offline example uses six explicit hub weights. The [national destination model](../tools/location_explorer/expanded.py) routes that component to regional and national hubs. In the housing experiment, only the local component grows. The population display includes all 6,000 new residents, while the demand calculation keeps the destination component and baseline supply weights fixed. The 1 km circle is a separate population count.

## 4. Read the national figures in context

The cover reports a separate research calculation using the December 20, 2026 supply observation in South Korea. The 2,730,954 residential points represent population locations. They are not individual people. The analysis evaluated 14,407 candidate sites in 10,401 groups and excluded 180 pending or reserve sites. It held the geography and population distribution fixed when refreshing dentist supply.

The [snapshot-backed explorer](../tools/location_explorer/README.md) and the standalone demo answer different questions. The explorer exposes pooled practice comparisons for one or three entrants. The demo reproduces the two-view calculation for one, two or three entrants with synthetic inputs. Neither the demo nor the archived national screenshot reproduces the December research rankings.

## What the checks establish

- [Accounting and counterexamples](../tools/location_explorer/test_entry_scenarios.py) cover identical entrants, local gaps in supply and housing sensitivity. [Grouping tests](../tools/location_explorer/test_comparison_groups.py) cover duplicates, input order and long chains.
- [Browser-side checks](../tools/site_lab/test_site_lab.js) run the JavaScript embedded in the released HTML. CI also regenerates the demo and cover and compares them with the committed versions.
- [Release tests](../tests/test_release_commit_verifier.py) exercise recovery when data publication fails. Collection and adoption are separate operations.

These checks verify arithmetic and software behavior. They cannot establish that a person will cross a road, choose a specific practice or make a particular number of visits. The model uses straight-line distances and has no calibration against patient-level choices.
