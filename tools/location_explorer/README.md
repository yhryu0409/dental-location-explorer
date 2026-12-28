# Nationwide location explorer

The explorer maps candidate sites in South Korea. Select a site to see which neighborhoods contribute to its modeled demand, compare one- and three-dentist scenarios, and inspect how nearby practices affect each estimate. The map uses Korean place names and labels.

![The Ulsan view shows modeled entry demand, nearby practices, and resident locations.](../../docs/images/location-explorer.jpg)

The screenshot shows one candidate in Ulsan. Counts express resident-equivalents under the selected scenario. Basemap © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

## Choose a view

| Page | Question | Inputs |
| :--- | :--- | :--- |
| [Offline Site Lab](../../docs/site-lab.html) | Does a nearby housing development change which site ranks first? | Embedded synthetic city. Open the [download](https://github.com/yhryu0409/dental-location-explorer/releases/latest/download/site-lab.html) directly. |
| `/` | Where does the candidate’s score come from? | Base release and origin matrices |
| `/strategy.html` | Which areas remain attractive under local or growth assumptions? | Regional strategy releases |
| `/destination.html` | How strongly do destination hubs redirect demand? | Cluster and destination inputs, plus optional supplementary points |
| `/practice.html` | How does entry compare with current practices? | Expanded candidate model, supplementary points and matching cluster release |

The practice view ranks one real candidate per comparison group. Changing team size can change which member represents the group. A search for a member address finds the entire group. The default includes areas with no incumbent clinics. The incumbent distribution weights each practice by its reported dentist count.

## Run the offline checks

From the repository root, install the optional geographic analysis dependencies in a virtual environment with Python 3.10 or 3.11. The browser calculation and interface tests run on Node.js 22 in CI.

```sh
python3 -m pip install -r tools/location_explorer/requirements.txt
python3 -m unittest discover -s tools/location_explorer -p 'test_*.py'
node --test tools/location_explorer/test_*.js
```

The fixture-based tests check that a team shares the available demand, overlapping catchments retain a stable representative, and each origin's full population is accounted for after redistribution. An observed zero and an unavailable observation stay distinct. Integration tests of archived national observations skip when the corresponding snapshot is absent.

## Run with a research snapshot

The nationwide server requires a separately stored research snapshot. The expected directory tree contains the base release pointer at `research/refresh_20261013/latest.json`, its pinned inputs and sparse matrices, and the precomputed regional strategy releases. The practice comparison additionally reads the latest.json pointers under research/medical_clusters, research/candidate_points and research/candidate_model. The expanded calculation validates the pinned input hashes before returning results.

```sh
export DENTAL_EXPLORER_DATA_ROOT=/path/to/snapshot-root
python3 tools/location_explorer/server.py --port 8877
```

Open `http://127.0.0.1:8877` for the candidate map and `/strategy.html` for the local and growth scenarios. Basemap tiles and the Leaflet client load over the internet. Candidate records, scenario results, and provenance come from the local server. Each candidate is evaluated in a separate entry scenario.
