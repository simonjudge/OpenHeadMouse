# Colab viewer analysis and calculations

For notebook setup, import and playback, see the [Colab viewer guide](../colab_session_viewer/README.md).

## Where to inspect the calculations

The notebook is a launcher, not a second implementation of the statistics.
Calculation functions have docstrings describing inputs, units, formulas,
selection rules, aggregation and unavailable/degenerate results. Use the
function names below with your editor's **Go to Symbol** or text search.
The table **Field keys** describe the displayed/exported columns in column order.

| Measures or step | Source and calculation functions |
|---|---|
| Main participant results and session aggregation | [data.py](../colab_session_viewer/data.py): `participant_rows`. This is the main entry point; the UI's [app.py](../colab_session_viewer/app.py) `summary_rows` passes global settings. Session tables call the same function with one session. |
| Planned ID | [data.py](../colab_session_viewer/data.py): `planned_id` calculates `log2(D/W + 1)` from actual saved start/target distance and width; `participant_rows` averages per-target IDs. |
| MT, Ae, We, IDe, errors and throughput | [fitts_law/results.py](../fitts_law/results.py): `FittsStats.summary`, `effective_amplitude`, `_axis_signed_error`, `effective_width`, `index_of_difficulty`, `error_rate`, `throughput_bits_per_s`. Ae is mean Euclidean start-to-click distance; We is `4.133 * sample SD` of projected click error; IDe is `log2(Ae/We+1)`; TP is IDe/mean MT. |
| Cursor path TRE, TAC, MDC, ODC, MV, ME, MO | [fitts_law/results.py](../fitts_law/results.py): `path_points`, `task_axis_coords`, `_sign_changes`, `path_measures` and its seven metric helpers; `accuracy_summary` averages usable targets. |
| MTnodwell, adjusted throughput, validity counts | [selection_stats.py](../colab_session_viewer/selection_stats.py): `alternative_selection_rows` calculates the separate no-dwell table, using [dwell.py](../colab_session_viewer/dwell.py) `selection_settings` to validate metadata. The duration comes from **each participant/session's imported `dwell_time_s`**, supplied in its manifest row or manual import controls, alongside `selection_method`. For each dwell target, subtract that session's supplied duration from its recorded MT **before** filtering negative results and averaging. Recalculate IDe on valid adjusted targets for adjusted TP; do not subtract a duration from an aggregated mean. No fixed duration is taken from the code or inferred from inside-target residence. |
| First-entry selection | [selection_stats.py](../colab_session_viewer/selection_stats.py): `first_entry_trial` and `alternative_selection_rows` estimate contact and calculate first-entry movement time, nominal-width ID and throughput. |
| Dwell residence, settling, cursor/head movement and ranges | [dwell.py](../colab_session_viewer/dwell.py): `target_intervals` solves line-segment/circle intersections; `_window_points` interpolates visit endpoints; `_trial_dwell` calculates per-target estimates; `selection_summary` averages available estimates and reports denominators. |
| Excluded targets and their head intervals | [data.py](../colab_session_viewer/data.py): `retained_trials` removes the first N targets **per file**; `_target_sample_mask` removes their inclusive host-clock intervals from head estimates. |
| Recording-opening and hold-opening exclusions | [data.py](../colab_session_viewer/data.py): `_head_movement_mask`, `_holds_after_opening`, `_hold_sample_mask`, `head_pretest_summary`. Hold opening applies to rest and all four directional holds; neither control modifies calibration/reference data. |
| Head speed, acceleration, sampling rate and raw Euler ranges | [core/session_stats.py](../core/session_stats.py): `SessionStats.times`, `_usable_intervals`, `angular_speed_series`, `angular_acceleration_series`, `sampling_stats`, `cervical_rom` and summary helpers. Speed is geodesic quaternion angle/dt; acceleration is absolute change in scalar speed/dt. |
| Exclusion-safe kinematics and relative movement ranges | [data.py](../colab_session_viewer/data.py): `_movement_series` splits retained runs before differentiating; `head_range_diagnostics` unwraps reference-relative Euler angles and measures max-min. `participant_rows` pools usable dynamics values and takes the largest within-recording range per axis. |
| Initial-rest pose, directional held poses and offsets | [session_viewer/pretest_stats.py](../session_viewer/pretest_stats.py): `_mean`, `_std`, `_pose_stats`, `head_initial_rest_stats`, `head_range_of_movement_stats`, `summarise_pretest`. [data.py](../colab_session_viewer/data.py) `head_pretest_summary` adds exclusions/calibration-relative yaw and `_circular_mean_deg`; `participant_rows` aggregates sessions and separately calculates full movement-exercise max-min ranges. |
| Cursor initial-rest steadiness and exercise extremes | [session_viewer/pretest_stats.py](../session_viewer/pretest_stats.py): `cursor_initial_rest_stats`, `cursor_range_of_movement_stats`. These shared desktop pre-test measures are not included in the notebook's head-only pre-test panel. |
| Saved calibration and playback reference | [core/recorder.py](../core/recorder.py): `Recorder.set_calibration` stores supplied neutral and relative-pose spread. [data.py](../colab_session_viewer/data.py): `calibration_mean_yaw`. [mesh_visualizer.py](../session_viewer/mesh_visualizer.py): `calculate_neutral_quaternion` chooses recenter/calibration/rest/startup reference, in that order. |
| Quaternion angles, distances and held-pose mean | [core/quaternion_math.py](../core/quaternion_math.py): `relative_rotation`, `to_euler_zyx`, `angle_between`, `mean_quaternion`. Scalar-first quaternions `[w,x,y,z]`; internal angles radians, displayed angles degrees. |
| Target outlier review | [outliers.py](../colab_session_viewer/outliers.py): `review_targets`. Per-participant sample-SD checks on retained movement time, distance and task-axis endpoint error; review checkboxes apply to all Fitts tables, never playback/head statistics. |
| Observed test conditions/counts | [data.py](../colab_session_viewer/data.py): `fitts_condition_rows`. Reads saved Fitts trials, not inferred settings or head measurements. |
| Playback plot cursor speed/distance and head series | [data.py](../colab_session_viewer/data.py): `playback_payload`; [viewer.js](../colab_session_viewer/viewer.js): `stateAt`, `pathMeasures`. The JavaScript path formulas mirror Python for seek-time feedback; main tables/CSVs are calculated in Python. |
| Table grouping, display rounding and exports | [data.py](../colab_session_viewer/data.py): `participant_tables`, `column_label`, `field_description`, `format_number`, `summary_csv`; [app.py](../colab_session_viewer/app.py): `_refresh_table`, `_table_html`. Table grouping does not recompute measures. Rounding is display/export-only; calculations retain precision. |

### Reading the results correctly

- **Main Fitts results pool targets**, including misses, after global first-N
  exclusions. Overall IDe/TP are recalculated from that pool, not averaged from
  conditions. The current Euclidean Ae and cross-condition pooling are legacy
  descriptive formulas, not sequence-level task-axis ISO throughput.
- **Path/dwell means average per-target estimates**, equally, over the available
  contributing targets. They are not time-weighted; coverage counts identify
  the denominator. Effective Fitts width uses **sample SD** (`n-1`), whereas
  held-pose/pre-test spread uses **population SD** (`n`). Zero effective width
  has a documented legacy zero IDe/TP result, not a reliable performance estimate.
- **Head aggregation differs by measure**: speeds/accelerations pool usable
  interval values; participant movement range takes the largest recording's
  range; pre-test values average available session summaries equally (yaw means
  circularly). These are not interchangeable with pooling every head sample.
- **Raw playback and analysed statistics differ deliberately**: playback retains
  excluded data and marks grey periods; summary exclusions operate in Python.
  Graphs forward-fill dynamics for display, while statistics use interval values.
- **Desktop scope is explicit**: [session_viewer.py](../session_viewer/session_viewer.py)
  `_refresh_stats_widget` uses the full loaded head stream, `_calculate_dynamics`
  uses `SessionStats`; [fitts_playback.py](../session_viewer/fitts_playback.py)
  `_refresh_summary` uses `FittsStats`, `_prepare_series` prepares cursor graphs
  and `_on_clock_time` calculates live path feedback. Desktop Fitts exclusions
  use `repetition_index`, not the notebook's first-N targets, and do not implement
  notebook target-review/dwell controls.

For executable examples and edge cases, see
[Fitts formulas](../tests/test_fitts_stats.py),
[head dynamics](../tests/test_session_stats.py),
[pre-test measures](../tests/test_fitts_pretest_stats.py),
[dwell estimates](../tests/test_colab_dwell.py),
[matching](../tests/test_colab_fitts_matching.py) and
[exclusions](../tests/test_colab_rest_exclusion.py).

## Dwell timing and movement estimates

**No-Dwell stats** is always shown below the main Fitts table, with its own
CSV and a single collapsed **Table Notes** section containing its field key,
individual-session table (including filenames) and a short analysis-scope note. It
has exactly the same columns and order as **Fitts stats**, recalculated on
adjusted movement times: its MT column is MTnodwell and its throughput column is
no-dwell throughput. The main Fitts table retains recorded movement times.
All three Fitts tables include error rate: a one-decimal percentage on screen,
followed by **(misses/contributing targets)**, e.g. **8.3% (2/24)**, and an
unrounded fraction in CSV exports. Contributing target and miss totals are
integer columns in these tables, including the individual-session breakdowns.

The **Dwell behaviour stats** table appears by default, with included dwell
targets, residence, settling and movement estimates and its own CSV. Under
**Table Notes**, individual sessions have the same columns, and **Dwell
contributing target counts** lists participant totals and individual-session
counts in a separate table and CSV. It uses the same first-target and review
exclusions as the main Fitts table.
For non-dwell/unknown selection, dwell-only fields show **-**, not zero.
Genuine zero counts or movements for dwell selection remain zero. Numeric CSVs
keep unavailable/inapplicable values blank, rather than inserting text dashes.

- **MTnodwell = recorded MT - configured dwell time** for dwell selection.
  Subtraction is performed **for each target using its session's duration**,
  before invalid times are excluded and the remaining adjusted times averaged;
  no duration is subtracted from an aggregated participant mean.
  Known non-dwell methods retain their original MT. Unknown methods are excluded
  from adjusted timing, not silently treated as non-dwell. Negative adjusted
  times are flagged and excluded only from adjusted timing; zero is retained.
- **No-dwell throughput** uses the pooled IDe of the valid adjusted targets
  divided by their average MTnodwell. A zero mean yields a blank throughput,
  not infinity. The **Contributing targets and omissions** list under **Table Notes** shows
  the available, contributing, unknown-method and too-short counts.
- **Dwell time (s)** lists the distinct configured durations from the manifest
  or import settings for the participant's dwell-labelled sessions, including
  sessions with no analysed targets. Different values are listed, not averaged.
- Dwell attempts are estimated as **all cursor visits inside the target**,
  summing time across visits. Cursor path length and total 3D head rotation are
  averaged per target. These paths never bridge exits/re-entries.
- **Dwell-period cursor path** and **head rotation** use the complete interval
  from click time minus that session's configured dwell time to click time,
  including movement outside the target. Each is averaged per eligible target.
  Cursor data is recorded per trial, so its estimate is unavailable if the
  period begins before the trial. Head movement can still be estimated if the
  head recording covers the full period. These estimates also apply to typing
  targets, independently of target geometry. Separate counts show cursor and
  head coverage.
- **Dwell-period cursor horizontal and vertical ranges** are the largest minus
  smallest sampled/interpolated cursor coordinate on each axis during that
  same interval, averaged per eligible target. They describe the spatial
  spread, not cumulative distance or the configured software tolerance; sparse
  samples or timer pauses can make them differ from the actual tolerance.
- **Settling time** is `(click time - configured dwell time) - first target
  contact time`, calculated per target then averaged. First contact is
  interpolated from cursor samples and includes tangency. It does not require
  selection inside the target; a negative value means the dwell period began
  before first contact. Without a recorded path or contact, settling is
  unavailable. The settling count shows contributing targets.
- **Final inside duration** runs from the final uninterrupted target entry to
  selection; a selection outside the target has zero final residence.

The configured dwell time is a setting, not an estimate; the dwell period is
defined as click time minus that setting through click time. The movement
within this period is estimated from sampled data. The period is not a recorded
software timer event; if a timer is paused or reset, it may differ from the
actual timer interval. Inside-target residence is also a trajectory-based
estimate and is not guaranteed to exceed configured dwell time:
the software can use a separate stability region, and a selection may miss.
Cursor boundaries are linearly interpolated between recorded samples, adding
the saved start position at trial start and click position at selection.
Sparse/event-driven sampling can miss brief exits or movement. Circular target
regions use radius width/2, matching pointing-task hit testing; typing targets
have different rectangular regions and are explicitly counted as unsupported
for spatial estimates (their timing can still be adjusted).

Head estimates require host timestamps and full head coverage of the relevant
inside-target intervals or click-relative dwell period. The head period uses the
recorded host-clock click time when available, otherwise the trial-relative
click time aligned to the trial's host-clock start. Quaternion boundary
rotations are interpolated; rotation sums can include tracker noise and depend
on sampling. Missing/partial coverage and missing cursor paths give blank estimates with contributing-target counts, not zero
movement. Means pool available per-target estimates, not duration-weighted means.
First-target exclusions apply first, followed by individual review exclusions.
The existing recording-opening
and initial-rest exclusions keep their existing scopes and do not redefine
these target-based dwell windows.

## Exclusions and aggregation

### First-entry selection stats

**First-entry selection stats** follows the No-Dwell stats table and uses the
same layout and column order as Fitts stats. It recalculates performance as if
each target had been selected the moment the cursor first touched it, as in
Ching, MacKenzie and Allison (2025), *Heads Will Roll: Alternative Head Pointing
for a Head-Mounted Display*, SUI '25,
[doi:10.1145/3694907.3765916](https://dl.acm.org/doi/10.1145/3694907.3765916).

- First contact is found by linear interpolation between saved cursor samples
  (with the saved start at time 0 and the click at selection), treating the
  cursor as a point against the circular target of radius width/2. The saved
  start is planned (usually the preceding target centre, but sometimes the
  screen centre), not necessarily the actual cursor position, so it can affect
  the first interpolated segment and
  start-to-contact distance. Sparse samples can miss brief visits. Contact
  includes tangency and starting inside the target.
- **MT** is the time from the trial's original start to first contact. The
  contact point replaces the click for amplitude, and path measures use the path
  up to that point.
- As in the paper, throughput uses nominal target width **W**, not click-spread
  **We**, because first-entry endpoints generally lie on the target edge. Each trial's
  **ID = log2(Aentry/W + 1)**, where Aentry is the start-to-contact distance;
  throughput is mean ID divided by mean first-entry MT. The column positions of
  effective width and IDe hold nominal width and first-entry ID.
- Trials that never touch the target, have no recorded path or use typing
  geometry are omitted and counted in **Contributing targets and omissions**.
  A trial that touched the target counts as a first-entry hit even if its click
  later missed.
- Each trial keeps its original start; this is a pooled reconstruction, not
  the paper's live sequence in which the next trial starts at the first-entry
  point.

### Planned-ID comparison and calculation review

The existing Fitts table's difficulty column is explicitly labelled
**Effective ID (IDe, bits)**. This is not planned ID:

- Planned **ID = log2(D/W + 1)** uses the saved start/target-centre distance D
  and target width W. Target count alone does not determine ID. Configured
  circle amplitude/radius can differ from actual presented movement distance,
  for example because of screen fitting or a different target sequence.
- **IDe = log2(Ae/We + 1)** uses measured endpoint spread, with
  **We = 4.133 × sample SD** of task-axis endpoint errors. Participants doing
  the same planned test can therefore have different IDe.

The original participant and session Fitts tables show **Planned ID average
(bits)** immediately before IDe, using the arithmetic mean across analysed
trials after target exclusions. A mixture of conditions has multiple IDs;
this column is their trial-weighted average, not a single configured setting.

Under **Fitts stats → Table Notes**, **Fitts test conditions by file**
provides a table with a CSV and ordered field key. Each row describes a saved
participant/Fitts file, using only its Fitts trials: lists of amplitude settings,
widths and block types, observed distinct target positions per condition/repetition,
observed repetitions per condition and recorded/analysed trial totals.
Targets per repetition and repetitions per condition are different settings.
The inventory uses all recorded trials; only the analysed-count column applies
first-target and review exclusions.

These recordings do not save the complete Fitts settings panel. Counts are
therefore labelled **observed**: incomplete runs, repeated positions or missing
repetitions cannot establish the intended target/repetition setting. For the
circle generator, saved amplitude is a configured radius, capped by screen fit;
it must not be confused with the start-to-target movement distance used for ID.

**Path TRE** is the average count of re-entries per usable path, not the number
of initial target entries or a percentage. The first entry is not counted;
paths with no re-entry contribute zero, so an average below 1 is expected.
The path-trial-count column is its denominator.

**Table 10: Clutch stats**, in the separate experimental clutch analysis cell, reports boundary contacts and estimated off-screen and on-screen clutches
separately from the main Fitts table. Its first measure, **Total Clutches / target**
(`total_clutch_mean`), is the proportion of eligible targets whose trajectory
contains **at least one on-screen OR off-screen clutch**. Each target contributes
1 or 0, even when it contains several episodes or both types:

`total_clutch_mean = total_clutch_count / total_clutch_trial_count`

`total_clutch_count` counts targets with any clutch, not episodes; the result is
a fraction from 0 to 1, not the sum of the separate per-target episode averages.
A positive from either detector establishes a clutched target even if the other
detector is unavailable. A zero requires both detectors to be available; a zero
from one type with the other unavailable is unknown and excluded from the total
denominator. With no eligible targets, the count and mean are blank.

The table also includes **raw episode totals**
(`boundary_count`, `clutch_count`, `onscreen_clutch_count`), eligible target counts
(`boundary_trial_count`, `clutch_trial_count`, `onscreen_clutch_trial_count`) and per-target averages
(`boundary_hits`, `clutch_mean`, `onscreen_clutch_mean`). The `clutch_*` result
names are retained for CSV compatibility and refer to **off-screen** clutches.
The types have different eligibility requirements, so their denominators may differ.
Individual-session rows and a dedicated
clutch-stats CSV use the same fields. First-target and review exclusions apply;
neither no-dwell nor first-entry tables include these measures.

Boundary counts use the saved event count when available: entering an edge
counts once, staying on it (including around a corner) does not add another,
and starting a trial on an edge is not a new event.

**Older recordings are calculated from cursor trajectories**
when screen dimensions are saved. An entry into the configured edge zone
counts as one estimated episode, combining all four sides. The first recorded
point in that zone starts an episode; the planned start position is not
prepended because it need not be the actual cursor position. The click is
included, and consecutive near-edge points count once. This fallback counts
near-edge visits, not proven exact boundary hits: older paths are canvas-local,
with an unknown offset from the screen. Missing paths or dimensions remain
unavailable, not zero; eligible paths with no contacts contribute zero.

Events outside the canvas or missed by the OS can be missed. Edge targets may
cause contacts without clutching, and a multi-monitor screen edge need not be
a desktop boundary. This is a proxy, not a validated clutch measure.

### Estimated headmouse clutches

Both measures below are operational estimates, not validated clutch detectors
or proof of intent. Counts and means include eligible misses and are pooled
across recordings rather than averaging session means.

Expand **Clutch estimate settings** in the experimental clutch cell to change these
thresholds and immediately recalculate participant and individual-session
results and downloads. **Reset clutch defaults** restores the values below.
Settings are kept in the controls, not in the main summary CSV, Table 10,
its individual-session rows or its dedicated CSV. They are not saved to the
recordings or used by desktop playback.
Clutch review playback uses the current settings and restarts when they change.
The near-edge zone also changes trajectory-based boundary estimates, but not
saved event counts. If the zone is at least half the width or height, estimates
requiring screen geometry are unavailable for that recording.

#### The eight settings

There are **three on-screen**, **three off-screen**, and **two data-quality**
settings. No separate plateau-duration, return-distance, return-angle,
return-window, reversal-hysteresis or absolute phase-duration controls remain.
The definitions deliberately reuse the existing thresholds instead.

| Setting / symbol | Default | Meaning |
|---|---:|---|
| `edge_zone_px` / `Z` | 30 logical px | Maximum cursor distance from a screen side. Also used for legacy boundary-contact estimates. |
| `still_axis_px` / `S` | 4 logical px | Maximum edge-normal displacement from the plateau's first position; **also** minimum inward cursor return from that position. |
| `outward_deg` / `H` | 2 deg | Minimum outward head rotation during the plateau; **also** minimum head reversal from its peak. |
| `onscreen_retreat_px` / `R` | 60 logical px | Minimum backward excursion along the fixed target axis; **also** displacement establishing each reversal. |
| `onscreen_speed_ratio` / `K` | 1.2 | Mean forward recovery speed must be **strictly greater than** `K` times mean backward speed. |
| `onscreen_opposition` / `Q` | 0.5 | Minimum cosine of opposition between the retreat and recovery displacement vectors. `0.5` means an angle of at least 120 deg; `1` requires exactly opposite vectors. |
| `max_cursor_gap_s` / `G_cursor` | 0.5 s | Largest consecutive cursor-sample gap allowed within an off-screen plateau **and return**, or an on-screen episode. |
| `max_head_gap_s` / `G_head` | 0.2 s | Largest head-sample gap spanning an eligible trial; **also** maximum shortfall at the head recording's end. |

All settings must be finite and non-negative. Gap limits must be positive,
`K >= 1`, and `0 <= Q <= 1`. A zero geometric/angular threshold removes that
minimum evidence requirement; zero `R` also removes the reversal noise floor.
Even at `Q = 0`, recovery must still point into the opposing half-plane
(angle strictly greater than 90 deg). These are exploratory controls, not
validated clinical thresholds.

#### Annotated synthetic cursor trajectories

![Actual x-y cursor trajectory plots with clutch highlights and all eight settings labelled](images/clutch-settings.png)

These are **x-y cursor trajectories**, not distance-versus-time graphs. The
screenshot uses the same SVG renderer as **Cumulative cursor paths**, with
instructional callouts added. Screen coordinates have their origin at the
top-left and y increases downwards; target circles and click dots retain the
interface's normal appearance. The brown part of the left trajectory is the
estimated E episode; the teal part of the right trajectory is the estimated O
episode. Labels show all six detector settings, the fixed approach axis,
nominal target radius, measured excursions and reset/return points `a`, `b`, `c`.
The shared `S` and `H` thresholds are used in both outward and return conditions.

Time and head rotation cannot be read from cursor-path shape alone: the speed
callout uses the recorded timestamps, the E angular callout uses the paired
head samples, and the two data-quality settings are explained below the plots.
The data is entirely synthetic, not recordings from a participant.

#### Clutch highlights on selected cursor paths

In the separate **Experimental clutch analysis** cell, choose a participant,
session and target to inspect its trajectory and playback. A wide, translucent **teal O** or **brown E**
stroke covers only the portion classified as that clutch type, leaving the
normal per-target path colour visible. The key is below the screen rectangle;
hover over a highlight for its trial-relative start/end times.

The existing-rule method uses the detector intervals in Table 10, including
E precedence over overlapping O candidates. The no-speed method omits the
return-speed requirement. The local-to-click candidate is described below.
The selected method controls the highlights and the
downloadable target-level classification table. The image-based method supplies
only target-level predictions and therefore has no interval highlights. Table
10 always uses the existing rules, independently of the selection. Main
cumulative plots and playback contain no clutch indicators.

The classification table lists every recorded target, its file-local number,
statistics status, manual label if uploaded, selected-method prediction and
available episode counts. These comparisons and image-model training include
all labelled targets regardless of main Fitts exclusions. See the
[viewer guide](../colab_session_viewer/README.md#experimental-clutch-analysis)
for the manual label format and participant-held-out visual classifier. Visual
methods need manual labels; unavailable predictions report whether labels,
other-participant Y/N training examples or a usable image are missing.

#### Local-to-click direction candidate

This experimental retrospective method looks for a retreat relative to the
direction from a candidate start toward the **eventual click**, instead of the
fixed direction from the first cursor point to the target. For each continuous
run, it searches sample triples in chronological order:

1. At candidate start `a`, draw an axis toward the click. A start at the click
   has no direction and is skipped.
2. At a later point `b`, movement projected onto that axis must be at least
   **Local retreat** (default 100 logical px) backwards from `a`.
3. A later point `c` must return to or beyond `a`'s projection. The vectors
   `a` to `b` and `b` to `c` must oppose by at least the shared opposition
   threshold `Q` (default 0.5); as with the existing method, they must point
   into opposing half-planes even when `Q` is zero. There is no speed test.

The first qualifying `a` to `c` interval is highlighted, and the search
resumes at `c` for further non-overlapping candidates. These are sample-based
review intervals, not validated clutch start/end annotations: an interval can
include other turns. Sampling gaps greater than `G_cursor` and duplicate
timestamps split runs; fewer than three usable points leaves the on-screen
result unavailable. The click is appended at the recorded trial end if needed,
subject to the same gap rule.

To reduce ordinary overshoot corrections, a candidate start more than one target
radius past the target plane is rejected, using the axis from the first recorded
cursor point to the target. The same guard is applied to each existing
off-screen episode at its start, using an interpolated cursor position. If the
initial axis cannot be determined, guarded results are unavailable. An
off-screen episode takes precedence over any overlapping on-screen candidate.
A positive from either detector is enough for a positive target; a negative
requires both to be assessable.

The local method uses the separate **Local retreat** control, shared `Q` and
`G_cursor`, and the off-screen and head-gap settings above. The fixed-axis
retreat `R` and speed ratio `K` do not affect it. Reset restores the local
threshold as well. This method and its 100 px default were explored using a
small hand-coded dataset and must not be treated as independently validated;
changing settings based on those same labels makes comparisons optimistic.
Table 10 remains based on the existing rules regardless of the selected method.

Episode boundaries are clipped to the timed cursor trajectory, linearly
interpolating an endpoint between recorded samples if needed, and including
the click when it is later than the final recorded sample. Highlight strokes
never bridge cursor gaps over `G_cursor` or duplicate timestamps, even though
the ordinary path connects saved positions. A stationary classified portion
may look like a highlighted dot or a short segment, not a long excursion.
Off-screen highlights need the paired head stream and saved screen dimensions;
on-screen highlights do not. No highlight can mean either no detected clutch
or unavailable evidence, not proof that no clutch occurred.

#### Off-screen estimate

An **off-screen** clutch is inferred boundary saturation followed by inward
return, not merely an edge visit. Cursor position is nearly stationary along
the edge-normal axis while the head continues outward, then both return.

For each of the four sides:

1. Use recorded cursor positions, not the planned trial start. For left/top,
   a sample is near the side when `coordinate <= Z`; for right/bottom,
   `coordinate >= extent - Z`, where extent is saved screen width/height.
   Find consecutive near-side runs.
2. Within each run, form a plateau from `a` through `b`: at least two cursor
   samples, each within `S` pixels of its first edge-normal coordinate
   (`abs(coordinate[i] - coordinate[a]) <= S`), and each consecutive gap
   at most `G_cursor`. Tangential motion is unrestricted. There is **no**
   separate minimum duration. When stability fails, consider the next
   plateau without bridging that failure.
3. Unwrap head yaw/pitch across +/-180 deg and linearly interpolate them on
   the shared host clock. Include all head samples inside the plateau as
   well as its interpolated endpoints, so an intervening peak is not missed.
   Define outward-signed angle `h`: positive yaw for left, negative yaw for
   right, positive pitch for top, negative pitch for bottom.
   Let `h_peak` be the plateau maximum. Require `h_peak - h[a] >= H`.
4. After `b`, seek the **first recorded cursor sample** `c` for which both
   inward displacement from the plateau's first coordinate is at least `S`
   and head reversal `h_peak - h[c] >= H`. Inward displacement is
   `coordinate[c] - coordinate[a]` at left/top and its negative at right/bottom.
   Do not cross a cursor gap greater than `G_cursor`. There is no separate
   return deadline: a slow but continuously sampled return can qualify.
5. The episode is `[t[a], t[c]]`, relative to trial start. Count one completed
   episode for this near-side run, then continue with later visits.
   Sort and merge overlapping/touching side detections, so a corner is one
   episode, not one per axis.

Using `H` for reversal and `S` for cursor departure can change annotation
endpoints compared with the previous separate 1-deg/20-px return thresholds.
Removing the deadline can also admit later continuously sampled returns.

Off-screen eligibility requires a `HeadMouse`/`OpenHeadMouse` label, finite
screen dimensions greater than `2*Z`, at least two recorded trajectory samples,
and at least two finite shared-clock head samples in the recording. The
head stream is sorted by host time; duplicate host timestamps keep the last
sample. Missing/non-finite host times or yaw/pitch make the head estimate
unavailable. The trial
must start within the head recording's coverage. Head gaps in the bracketing
samples for the whole trial, not only its candidate episode, must be no greater
than `G_head`. If the trial ends after the last head sample, a shortfall up to
`G_head` is allowed; interpolation **holds the last head angle constant** over
that tail, rather than inventing a continued rotation. A larger shortfall,
missing start coverage or an excessive internal gap makes the trial unavailable.
The recording's endpoint tolerance is not an extra setting.

Missing trial host times, empty/non-finite paths, decreasing cursor timestamps,
or path times outside the trial make this estimate unavailable. The click is
included at the trial's host-clock duration. Eligible zero-event trials,
including misses, contribute zero; unavailable trials do not. `clutch_mean`
is episode count divided by `clutch_trial_count`.

#### On-screen estimate

On-screen clutches are estimated from cursor movement alone, without requiring
head samples or screen dimensions. The operational pattern is a **backward
reset followed by faster recovery**, not simply an increase and decrease in
distance to the target. It can start immediately (an anticipatory reset) or
follow an approach that stopped short (a failed-approach reset). No preceding
pause or approach is required: that would exclude anticipatory resets.

For each `HeadMouse` or `OpenHeadMouse` trial:

1. Define one fixed unit vector `u` from the **first recorded cursor position**
   to the target centre, not from the planned start (which can differ from the
   real cursor position). At sample `i`, signed remaining distance is
   `r[i] = dot(target - cursor[i], u)`. Forward motion reduces `r`; backward
   motion increases it. If the first point is already within the nominal
   target radius, no reset is counted because the approach axis is unreliable.
2. Track a local minimum of `r` (reset start `a`), then a maximum (turnaround
   `b`). An `R`-pixel change establishes each reversal, ignoring smaller direction
   fluctuations. Equal extrema use the latest sample so an initial stationary
   wait does not inflate retreat duration.
3. The reset must start outside the target's nominal radius and not more than
   one target radius **past the target plane** (`r[a] >= -radius`). Backward
   displacement `A = r[b] - r[a]` must be at least `R`. No additional
   radial-distance-increase test is applied. The radius allowance avoids a
   hard centre-line decision for small positioning errors.
4. End the return at the **first recorded sample** `c` that regains the reset
   start's target-axis position (`r[c] <= r[a]`), not at the eventual closest
   point or click. Return displacement `B = r[b] - r[c]` therefore already
   satisfies `B >= A`; there is no independent return-distance threshold.
   If another backward reversal of at least `R` occurs before recovery,
   abandon the incomplete candidate and evaluate the new excursion.
   Count each recovered excursion once.
5. Define retreat duration `T_away = t[b] - t[a]`, recovery duration
   `T_back = t[c] - t[b]`, and corresponding mean target-axis speeds
   `v_away = A / T_away`, `v_back = B / T_back`. Require positive durations
   and `v_back > K * v_away`. There is no absolute phase-duration limit;
   the required speed difference is relative.
6. Let retreat vector `d_away = cursor[b] - cursor[a]` and recovery vector
   `d_back = cursor[c] - cursor[b]`. Require opposing motion and
   `-dot(d_away, d_back) >= Q * norm(d_away) * norm(d_back)`.
   This is the cosine-of-opposition condition; it rejects returns that head
   largely sideways instead of reversing the reset. Positive excursion and
   full recovery ensure nonzero displacement vectors.

This rejects the usual initial **throw and tracking correction**: moving
towards or beyond the target and tracking back does not contain a backward
reset before the target followed by faster recovery of that reset. Using a
fixed signed axis avoids interpreting an overshoot as a new retreat merely
because radial target distance increases. Ending the return at recovery also
prevents subsequent overshoot/settling from diluting its speed.

The nominal target radius is `width_px / 2`, derived from the recording, not
an extra tuning parameter. Euclidean distance is used for the start-outside-
target guard; `r` is used for retreat, recovery, speeds and the target-plane guard.

The recorded click is appended when later than the final trajectory sample.
Gaps over `G_cursor` and duplicate timestamps split the path; no episode spans
them. Decreasing timestamps, out-of-trial timestamps or non-finite paths make
the estimate unavailable. At least three consecutive usable samples are needed.
Edge visits do **not** by themselves split the path: a reset may briefly touch
an edge without demonstrating saturation. Confirmed off-screen episodes take
precedence: overlapping on-screen candidates are discarded when the paired
head-based estimate is available. Thus a visible reset can be labelled **E**
rather than **O**. Without usable head data this overlap check cannot be made.
The near-edge zone setting affects the off-screen detector and older boundary
estimates, not this target-axis calculation.

Counts are summed over eligible trials; `onscreen_clutch_mean` is total count
divided by `onscreen_clutch_trial_count`, including eligible zero-count trials.
These are exploratory defaults, **not a validated intent classifier**.
Large corrections with the same reset/recovery pattern may still qualify.
Small resets, insufficiently faster recoveries, incomplete, sideways or poorly
sampled resets can be missed.
A curved approach can make the original axis less representative. The nominal
radius is an approximation for non-circular targets. Event-driven sampling and
OS pointer processing further limit interpretation; zero means none detected,
not proof that none occurred. Validate visually and vary the exposed thresholds.

The off-screen definition assumes normal positive-gain headmouse directions
and recorded yaw/pitch from the device controlling the cursor. Inverted axes,
other mappings, mounting, latency or independent head/cursor devices can
invalidate it. Roll, displayed acceleration/speed graphs, saved boundary counts,
TRE, dwell settings and planned amplitude are not direct classification inputs.
Cursor samples are event-driven and can be absent outside the canvas; a
short, permitted gap does not prove that the cursor stayed still. Older
canvas-local coordinates have an unknown screen offset. Edge targets, noise,
sampling and unrelated movements can therefore cause false positives or missed
events. Neither head rotation nor these estimates establishes intent.

Below the distance graph, **O** (teal) marks an on-screen estimate and **E** (brown) an
off-screen/edge estimate. Each mark is centred on a line spanning that episode,
with both types on one compact row because overlapping detections are removed.
There are no text indicators beside playback or marks under speed/head graphs.
These annotations are
independent of the existing miss/exclusion background colours and remain
visible while paused or seeking. They use the completed trial retrospectively,
not as a real-time prediction or proof of intent. Playback shows all trials,
including excluded ones; desktop uses defaults and has the same single-row
strip below its distance graph.

To the right of the notebook session selector, use **<**, the **Trial** number
box, or **>** to pause and seek to a trial's start. **Zoom to trial** restricts
all graph timelines and the seek slider to that selected trial, with vertical
scales recalculated from samples in its interval; playback stops at its end.
Times remain seconds from the recording's playback origin, not trial-relative.
These notebook controls rebuild playback at the selected start; camera and
playback-display options reset. They do not filter statistics or hide excluded
trials. Changing sessions resets the trial number to 1; sessions without trials
disable these controls. Desktop has equivalent trial selection and timeline
zoom above the cursor playback (its existing vertical zoom is unchanged).

### Target review

The matched-target section has been removed. At the top of **Fitts results**,
**Target review** lists trials more than **3 sample standard deviations**
from their participant's average on any of:

- Recorded movement time (seconds).
- Euclidean start-to-click movement distance (pixels).
- Signed task-axis endpoint error (pixels), an additional accuracy check that
  helps identify gross misclicks when target distances vary.

The baseline pools that participant's Fitts files after first-N exclusions.
It is not condition-specific or iterative: review removals never change the
baseline. Zero-SD measures and pools with fewer than two trials cannot flag
targets. Each candidate shows participant-wide target number (matching the cursor
plot), file/session, within-file target number, measurement, mean, SD and z-score.

All **Include** checkboxes start checked. Untick individual candidates to remove
them from main Fitts, no-dwell and first-entry results, including per-session
tables, counts, dwell behaviour, condition analysed counts and CSVs.
Decisions persist within this viewer instance across settings changes; **Include
all reviewed targets** restores them. First-N-excluded targets cannot be
reintroduced by a review checkbox. Raw trials, playback, cursor-path plots and
head statistics are unchanged by review decisions.

[Soukoreff & MacKenzie (2004), footnote 8](https://www.yorku.ca/mack/ijhcs2004.html)
recommends investigating unusually large deviations in movement time/distance,
not automatically deleting misses. Endpoint error is an additional review
criterion, not a threshold attributed to that paper. Inspect candidates before
removal: a statistical flag alone does not establish an accidental selection.

The main Fitts table uses all remaining targets across each participant's files.
ID uses actual target geometry; IDe instead uses effective width derived from
click spread. Removing a target does not reconstruct any subsequent movement
or change its saved start-to-target distance.

Error rates are misses divided by contributing targets. First-entry error rate
is contact-based and therefore zero for its contributing subset: no-contact or
unestimable trials are reported separately under **Contributing targets and
omissions**, not treated as successful selections.

The **Fitts targets and hits** table shows distinct **Target widths (px)** and
**Target amplitudes (px)** immediately before **Planned ID min / max (bits)**.
These values come from the analysed Fitts trials after first-target and review
exclusions; multiple distinct settings are comma-separated. Width is the target
diameter for circular targets. Amplitude is the value saved in the trial file;
for circle tasks this is the configured radius (subject to screen fitting), not
necessarily the actual movement distance. The ID column gives the minimum and
maximum geometry-based difficulty, not effective ID; no remaining targets means
the measures are unavailable.

In playback, **missed target intervals have pink backgrounds** on both cursor
speed and distance-to-target graphs. The target circle is **red for a recorded
miss**, blue for a recorded hit (grey for excluded hits). Misses remain pink/red
even when excluded; raw outcomes are visible throughout their intervals, not
only after clicking. Head-graph exclusion shading is unchanged. Current planned
target ID in bits appears in the live cursor readout and **Selected session
statistics**, updating when seeking or playing. This is target difficulty
`log2(D/W + 1)`, not a target sequence number or an effective ID.

**Standards review:** The effective-width factor, sample SD, Shannon equation
and TP = IDe / mean MT follow the usual ISO-style formulation. However, the
legacy overall calculation pools different conditions and sessions, and Ae
is Euclidean start-to-click distance. The
[MacKenzie throughput reference](https://www.yorku.ca/mack/FittsLawSoftware/doc/Throughput.html)
specifies calculations per sequence of one A/W condition, task-axis projected
Ae, and an additional previous-endpoint adjustment for serial tasks. These
pooled results are therefore descriptive, not a fully standards-conformant
sequence-level throughput estimate. The legacy zero-We behaviour returns
zero IDe/TP; treat this as degenerate/unavailable, not zero performance.
The tables retain the existing formulas so their values remain comparable;
this feature does not silently revise historical throughput calculations.

For Python callers, `review_targets(sessions, exclude)` returns candidates;
`participant_rows` and `alternative_selection_rows` accept `excluded_trial_ids`
to omit reviewed trials without modifying sessions.

The **Exclusions** section is at the top of the viewer, before playback.
One integer **First targets per Fitts file** setting (default zero) applies to
all participants and sessions. Each input has its label directly above it.
Hover over the (?) beside each label for the control's concise scope; detailed
results and angle definitions are kept with the relevant **Table Notes**.
It drops the first N completed targets **of each Fitts file**, ordered by
`(start_time, trial_index)`. This deliberately differs from desktop's
per-condition `repetition_index` filter: N=2 removes two targets per test, not
two whole repetitions/conditions. Misses are targets too. If a file has N or
fewer targets it contributes none. The excluded targets' start-to-click
intervals, including both endpoints, are also omitted from head statistics
(initial pose, directional/task measures, movement ranges, speed and acceleration).
Paired files must have shared host timestamps; if these are unavailable, an
explicit error is shown instead of silently retaining those samples.

Exclusions apply to both summary tables/CSVs and the selected session's embedded
initial-pose and session-statistics panels. Changing a control refreshes playback
with the current settings. All original playback frames, targets and graph points
remain available to seek through. Excluded chart periods have grey background
bands behind the original coloured traces. Excluded targets remain grey,
not removed; raw pose/cursor readouts remain inspectable and identify exclusions.
Grey head-chart backgrounds mark either time exclusion or an excluded target interval.
The statistical scopes of the two time controls remain separate as described below.

The summaries are split into six tables, each with one row per participant
across all their sessions and its own CSV download. The combined download above
the participant tables is **Download all summary measures (CSV)**.

Table columns size to their content rather than using equal fixed widths, with
bold headers. Every table (including range diagnostics) has a collapsed
**Table Notes** section with a readable two-column **Field key** table: the field
label and wrapping CSV key on the left, its meaning, units and calculation on the
right. Rows are top-aligned, padded and alternately shaded. Definitions follow
the result column order and apply to both participant and individual-session
tables; they are not repeated below the session table.
Hover over any data-table heading to see its CSV field name and a concise
description of what it measures.

Calculation details, including no-dwell adjustments and first-entry interpolation
limitations, sit with the relevant field. Only shared analysis scope and method
references remain separate. **Individual sessions**, contributing-target omissions
and initial-position angle references remain within **Table Notes**. Coverage is
an aligned participant-by-count table, hiding omission categories that are zero
for every participant. There is no separate
**Source files** section; filenames are listed with individual sessions.

**Each hold opening (s)** defaults to **1.0 seconds** in the
notebook's session section. Set it to 0 to use each whole hold. Initial-position
measurements use **only samples labelled `initial_rest.hold`**, never the
preceding `initial_rest.move` phase. The skip is timed from the saved hold-start
time, not the recording start; without a saved hold-start time, it starts at the
first labelled hold sample. Each separate initial-rest or left/right/up/down hold has its own opening
excluded. Changing this control immediately updates initial-rest averages,
spread (SD), usable sample count/duration, summary meshes and offsets measured
from rest, directional means/SDs, exercise ranges/SDs and recording movement
statistics/diagnostics. Move phases remain subject to their normal scopes and
are not trimmed by this control. The applied duration keeps the legacy key `initial_rest_exclude_s` in the
initial-position and combined summary CSVs.

This is an analysis exclusion, **not recalibration**: saved calibration heading,
playback poses, the original reference pose and pointing results stay unchanged.
Raw excluded samples remain visible with grey backgrounds on head charts.
Speed/acceleration calculations split at exclusion gaps rather than bridging them.
Fully excluded directional holds have blank means/SDs/offsets; their preceding
move samples are never substituted for held-pose measurements.
If no samples remain, the session's rest-pose estimates and offsets from rest
are blank and an explicit notice names the session; saved calibration heading
is still shown. The preceding phase is never substituted. Participant rest-pose
averages use only sessions with available estimates.

**Skip opening of head recording (s)** independently defaults to **1.0 seconds**.
Both time controls are next to each other, to the right of the single
target-exclusion box (wrapping on narrow screens). The recording exclusion
starts at each head recording's first sample, using the same clock selection
as angular speed: provider timestamps, or host timestamps when a provider clock
resets/jumps and a complete host clock is available. Samples exactly at the
cutoff are retained. Set 0 to include the full recording.

This second control changes Head movement stats and its range checks, including
the embedded session-statistics panel:
relative ranges, angular speed and angular acceleration are recalculated from
retained samples, without intervals crossing the cutoff, excluded target
intervals or file boundaries.
The original reference pose and angle unwrapping are preserved. Calibration,
playback poses, initial-rest results, movement-exercise results and pointing results
stay unchanged. Original sample counts/durations in Session summary are also
unchanged. Head movement stats reports the retained sample count and exports
the applied setting as `head_opening_exclude_s`. If no samples remain, estimates
are blank and an explicit notice names the session; a single retained sample
has zero range but no speed or acceleration estimate.

Every main summary table has **Individual sessions** within its collapsed
**Table Notes**. Expand the notes to inspect all sessions in a single table with
participant and session labels, without filename columns. The opening-duration and target-exclusion
settings apply identically to participant and session rows. Single-session
values are recalculated from that session's own data, not a division of the
participant result. Session inspection rows do not add observations to the
participant CSV or change participant weighting.

For Python callers, `participant_rows(..., initial_rest_exclude_s=1.0)` and
`head_pretest_summary(..., initial_rest_exclude_s=1.0)` apply the same analysis
rule. These lower-level helpers default to 0 to preserve existing callers and
unmodified standalone playback summaries; the notebook controls default to 1
and explicitly pass their values into playback.
`participant_rows(..., head_opening_exclude_s=1.0)` and
`head_range_diagnostics(..., head_opening_exclude_s=1.0)` apply the recording
exclusion; these also default to 0 for existing Python callers.
`playback_payload(..., exclude_first_targets=N, initial_rest_exclude_s=1.0,
head_opening_exclude_s=1.0)` applies all three settings to the selected session.
`head_pretest_summary(..., exclude_first_targets=N)` excludes target intervals
from head pre-test measurements too.

1. **Session summary:** session/file counts, head sample count, summed head
   recording duration. Movement measures are in their own table.
2. **Initial head positions:** head pose in degrees during `initial_rest.hold`,
   after the opening exclusion, not the preceding move-to-rest phase, later
   session data or cursor/pixel measurements. Under the table, each
   participant has a wireframe. Three yaw columns show **recorded yaw** during
   initial rest, **yaw from calibration heading** during initial rest, and
   **calibration heading** (yaw of the average saved calibration pose).
   Recorded yaw is not necessarily a compass heading: gravity cannot determine
   yaw, and webcam pose is relative to the camera. Yaw from calibration heading
   removes only calibration yaw using a 3D rotation; pitch and roll retain the
   recorded tilt, without removing the full reference pose.
   **xIMU3 and AirPods pitch/roll are gravity-referenced tilt estimates** from
   AHRS/CoreMotion sensor fusion. Pitch zero means the aligned forward axis is
   horizontal; roll zero means no lateral tilt. Sensor mounting/fit and
   acceleration/fusion errors affect correspondence to anatomical head tilt.
   **Camera-based pitch/roll are camera-referenced**, with zero at the model's
   canonical level pose in that frame, not necessarily gravity-level:
   camera tilt changes the reference.
   xIMU3 yaw can be magnetically referenced when its magnetometer is enabled
   and reliable; AirPods yaw uses an arbitrary heading reference and can drift.
   Recorded yaw and calibration heading both use the tracker's heading zero;
   yaw from calibration heading is zero when facing the saved calibration heading.
   The initial-position section shows head-mesh reference diagrams for side-view
   pitch zero, front-view roll zero, and top-view yaw zero at the neutral/reference
   pose. Each diagram marks zero and the positive/negative directions with
   arrows in the matching angle color. **Table Notes** defines the head axes,
   sign directions and colors used by participant plots.
   Calibration heading comes from the average of saved calibration sample
   quaternions, or the saved neutral quaternion when samples are unavailable,
   never an inferred first-second/rest reference. **Wireframes use calibration
   heading with average initial-rest pitch/roll**, not either initial yaw column.
   Without calibration, recorded yaw remains available, yaw from calibration
   heading and calibration heading are blank, and the wireframe reports the missing calibration pose.
   Initial-rest yaw uses circular means to handle the +/-180 degree boundary.
   Participant means average available session measurements, with yaw again
   averaged circularly. Calibration recorded during initial rest can naturally
   yield near-zero initial yaw.
   Participant plots have signed head axes (X forward, Y left, Z up): positive
   yaw is left, positive pitch is up, and positive roll is left ear down;
   negative values are the opposite. Solid axes are positive and dashed
   axes negative. Plots are front-on: zero yaw, pitch and roll faces straight
   out of the screen, with the forward axis pointing at the viewer.
   Pitch and yaw values appear at the positive rotation-axis tips (Y and Z).
   Colours identify rotation angles, not anatomical X/Y/Z: X forward is the
   roll axis (blue), Y left the pitch axis (red), and Z up the yaw axis (green).
   Participant wireframes show the available reference pose; missing yaw
   reference or initial-pose data are not manufactured.
3. **Range of movement stats:** only `range_of_movement.*` task data. Columns
   containing `task_yaw_range`, `task_pitch_range` and `task_roll_range` measure
   the angle span across move and hold samples within each session, averaged
   across available sessions. Directional pose/extremes and between-direction
   ranges use the existing hold-phase statistics. Offsets reference initial rest.
   Each axis also shows **exercise SD**, the population SD of unwrapped recorded
   angles across move and hold samples. Each directional average is followed by
   its **hold SD**, the population SD during that hold only. SD uses divisor n;
   participant values average available session SDs equally, rather than pooling
   samples or calculating the SD of session ranges. Exercise SD describes the
   exercise's spread, whereas hold SD describes steadiness; neither is an
   uncertainty estimate for the movement range. Skipped target intervals and
   each directional hold's opening are removed; the recording-opening control
   does not trim this exercise.
   No Fitts, initial-rest or unlabelled samples contribute to ROM ranges.
   Without recorded ROM tasks, cells stay blank; whole-session ranges are never
   substituted.
   Only head measures are included, not cursor positions or pixel ranges.
4. **Head movement stats:** average/largest angular speed and acceleration
   across recordings after recording-opening, hold-opening and target-interval
   exclusions, plus relative yaw/pitch/roll ranges. These differ
   from the movement-exercise-only table. Speed and acceleration use changes
   between consecutive samples in each file, never across gaps between files.
   Speed measures the shortest 3D turn between poses; acceleration measures how
   quickly that speed changes. Relative angles remove the full reference pose
   using `inverse(reference) * recorded pose`, then extract yaw, pitch and roll.
   Movement range is the largest minus smallest angle after removing jumps at
   +/-180 degrees. **Relative pitch/roll ranges do not measure tilt from
   gravity**, even for IMUs: a tilted reference pose can mix heading changes
   into relative pitch/roll. Initial-position pitch/roll instead use recorded
   tilt. Playback angle graphs also show relative pose; the mesh can be toggled.
   Each participant's range is the **largest single-recording range** per angle,
   not a range spanning different reference poses or angle wraps in different
   files. Apart from excluded intervals, recordings include preparation,
   the movement exercise and unlabelled data, not just pointing.

   Expand **Movement range checks by recording** for analysed-recording and
   pointing-task-only (`fitts_test`) ranges, sample counts, largest relative
   pitch away from zero and a count of samples at `|relative pitch| >= 80 deg`.
   Near +/-90 degrees pitch, yaw and roll become difficult to separate, even
   when calculated from 3D rotations. A heading change can also change relative
   pitch/roll when the reference pose is tilted.
   No drift correction, clipping or outlier deletion is applied. Unlabelled
   recordings have no pointing-task-only estimate, so those cells are blank.
5. **Fitts targets and hits:** recorded/excluded/analyzed target counts, hits
   and error rate.
6. **Fitts stats:**
   pooled effective amplitude/width, index of difficulty, movement time,
   throughput, computed by the same `FittsStats.summary` as the
   desktop viewer, **not** an unweighted average of file summaries, and the seven
   path-accuracy measures averaged over usable retained paths.

Columns ending in `_session_mean` are averages of available session-level task
measurements. Individual review exclusions change Fitts/dwell results only;
first-target exclusions also remove associated time intervals from head statistics.
Displayed measurements and numeric CSV fields use **one decimal place**.
Target totals, hits, misses, excluded-target counts and target-coverage counts
are **integers**, not one-decimal numbers. CSV `error_rate` fractions retain precision to avoid
rounding small nonzero error rates to zero. On screen, error rates are one-decimal
percentages. Calculations and `viewer.summary_rows()` retain full precision; rounding
is for presentation/export only. Playback readouts also use one decimal place.

Tables use compact, wrapping headings and fixed-width layout rather than long
machine-readable field names. Hover over a heading for its full CSV field name.
Related columns have a fixed order independent of file import order: yaw,
pitch, roll, with **all measures for each axis together**. Initial-pose averages
sit beside their SDs. Movement-exercise columns group yaw range/SD and left/right
hold average/SD/offset first, then pitch range/SD and up/down holds, then roll
range/SD. Main tables, individual-session tables, diagnostics, field keys and
their CSV columns use the same axis order.
The compact movement-exercise table shows task angle ranges followed by directional averages
and offsets; the combined CSV retains additional detailed hold-phase measures.
Source filenames are listed alongside participant/session labels under
**Table Notes → Individual sessions**, rather than in a duplicate source-file list.
If source filenames are unavailable this is stated explicitly.

Each available initial head-pose plot has a **download svg** link immediately
beside its participant heading, e.g. **A - (download svg)**. It saves the displayed
mesh and axes, respecting the current display-only yaw/pitch/roll zero settings.
Unavailable poses have no download link. Saved images contain participant labels;
treat them as participant data.

Seconds, degrees, pixels and bits/s are indicated in column names. Error rate
is a percentage on screen and a fraction in CSVs. Blank cells/CSV fields indicate unavailable
measurements, including pointing measures when no targets remain. A zero
effective width/throughput with insufficient endpoint variance follows the
existing desktop formula; it is not a claim of measurable throughput.
The expandable **selected session statistics** and **Initial pose and range of
movement** panels apply the same exclusions as that session's rows in the
summary tables. Participant statistics retain their existing aggregation.

Download the CSVs before the runtime ends. The combined **Download all summary
measures (CSV)** and `viewer.summary_rows()` remain available, including the
maximum within-recording head ranges (distinct from task-only ROM).
Uploaded data/import assignments
exist only in this runtime; keep source files and manifests to reproduce an
analysis. Rerunning the viewer cell starts an empty collection. Clear notebook
outputs before sharing participant-sensitive notebooks.

