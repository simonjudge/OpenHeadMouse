import io
from datetime import datetime, timezone

import pytest
from openpyxl import Workbook

from colab_session_viewer.app import NotebookViewer
from colab_session_viewer.clutch_experiments import (
    local_direction_estimates, path_image, read_labels, visual_estimates, visual_shape_estimates,
)
from colab_session_viewer.data import Session
from fitts_law.clutch import ClutchSettings, clutch_episodes, onscreen_episodes
from tests.test_fitts_clutch import META, onscreen_trial, samples, trial
from dataclasses import replace


def examples(participant, name=None):
    positive = onscreen_trial()
    negative = replace(positive, trajectory=[[0, 100, 300], [.2, 200, 300], [.4, 300, 300]])
    return Session(participant, name or "Test 1", trials=[positive, negative],
                   metadata=META, fitts_filename="test.json")


def local_trial():
    return replace(trial(), click_pos=(400, 300), trajectory=[
        [0, 100, 300], [.2, 350, 420], [.4, 350, 520],
        [.6, 350, 420], [.8, 400, 300],
    ])


def local_estimate(target, head=(), *, threshold=80):
    session = Session("A", "Test 1", trials=[target], samples=list(head), metadata=META)
    return local_direction_estimates([session], ClutchSettings(), retreat_px=threshold)[(id(session), 1)]


def test_local_direction_finds_curved_retreat_without_speed_or_head_data():
    target = local_trial()
    assert onscreen_episodes([target], META, require_faster_return=False) == [[]]
    estimate = local_estimate(target)
    assert estimate.total == 1
    assert estimate.edge is None
    assert estimate.onscreen == [(.2, .6)]
    assert local_estimate(target, threshold=100).total is None
    with pytest.raises(ValueError, match="threshold"):
        local_estimate(target, threshold=0)


def test_local_direction_rejects_overshoot_incomplete_recovery_and_gaps():
    overshoot = replace(trial(), click_pos=(400, 300), trajectory=[
        [0, 100, 300], [.2, 500, 300], [.4, 350, 300],
        [.6, 500, 300], [.8, 400, 300],
    ])
    assert local_estimate(overshoot, samples()).total == 0
    incomplete = replace(local_trial(), trajectory=local_trial().trajectory[:3] + [[.6, 350, 450]])
    assert local_estimate(incomplete).onscreen == []
    perpendicular = replace(trial(), click_pos=(400, 300), trajectory=[
        [0, 100, 300], [.2, 0, 400], [.4, 100, 500],
    ])
    assert local_estimate(perpendicular, threshold=100).onscreen == []
    for boundary in (.2, .8):  # duplicate timestamp or a long gap
        path = [[0, 100, 300], [.1, 100, 300], [.2, 100, 300],
                [boundary, 0, 300], [boundary + .1, 100, 300], [boundary + .2, 100, 300]]
        assert local_estimate(replace(trial(), trajectory=path), threshold=100).onscreen == []


def test_local_edge_precedence_guard_and_unavailable_axis():
    target = trial()
    assert clutch_episodes([target], samples(), META) == [[(.2, .55)]]
    estimate = local_estimate(target, samples(), threshold=100)
    assert estimate.edge == [(.2, .55)]
    assert estimate.onscreen == []
    assert estimate.total == 1
    overshoot = replace(target, target_pos=(20, 300))
    assert clutch_episodes([overshoot], samples(), META) == [[(.2, .55)]]
    assert local_estimate(overshoot, samples(), threshold=100).total == 0
    unavailable = replace(target, target_pos=target.trajectory[0][1:])
    estimate = local_estimate(unavailable, samples(), threshold=100)
    assert estimate.edge is None
    assert estimate.onscreen is None
    assert estimate.total is None
    invalid_click = replace(local_trial(), click_pos=(float("nan"), 300))
    assert local_estimate(invalid_click, samples()).total is None


def test_local_direction_reports_multiple_non_overlapping_candidates():
    target = replace(trial(), click_pos=(400, 300), trajectory=[
        [0, 250, 300], [.1, 150, 300], [.2, 250, 300],
        [.3, 100, 300], [.4, 250, 300], [.5, 400, 300],
    ])
    assert local_estimate(target, threshold=100).onscreen == [(0, .2), (.2, .4)]


def test_local_method_selection_updates_highlights_playback_and_not_table_10():
    session = examples("A")
    session.trials[0] = local_trial()
    viewer = NotebookViewer()
    viewer._add_sessions([session])
    original_table = viewer.clutch_table.value
    viewer.clutch_method.value = "local"
    assert not viewer.clutch_local_retreat.disabled
    assert viewer._clutch_estimates[(id(session), 1)].total is None
    viewer.clutch_local_retreat.value = 80
    assert viewer._clutch_estimates[(id(session), 1)].onscreen == [(.2, .6)]
    assert "clutch-highlight" in viewer.clutch_plot.value
    assert "&quot;show_clutches&quot;: true" in viewer.clutch_playback.value
    assert "&quot;onscreen_clutches&quot;: [[0.2, 0.6]]" in viewer.clutch_playback.value
    assert viewer.clutch_table.value == original_table
    viewer.clutch_method.value = "rules"
    assert viewer.clutch_local_retreat.disabled


def test_manual_csv_and_xlsx_match_test_number_and_reject_bad_labels():
    item = examples("A", "A - test 1 - recording")
    csv = b"Participant,Test,Target,Clutch?,Confidence\nA,1,1,Y,?\nA,1,2,N,\n"
    expected = {(id(item), 1): True, (id(item), 2): False}
    assert read_labels("labels.csv", csv, [item]) == expected
    workbook = Workbook()
    workbook.active.append(["Participant", "Test", "Target", "Clutch?", "Confidence"])
    workbook.active.append(["A", 1, 1, "Y", "?"])
    workbook.active.append(["A", 1, 2, "N", None])
    stream = io.BytesIO()
    workbook.save(stream)
    assert read_labels("labels.xlsx", stream.getvalue(), [item]) == expected
    with pytest.raises(ValueError, match="must be Y or N"):
        read_labels("labels.csv", csv.replace(b"1,Y", b"1,"), [item])
    with pytest.raises(ValueError, match="duplicate"):
        read_labels("labels.csv", csv + b"A,1,1,N,\n", [item])
    with pytest.raises(ValueError, match="does not match exactly one"):
        read_labels("labels.csv", csv, [item, examples("A", "A test 1 duplicate")])


def test_visual_predictions_hold_out_the_entire_participant_and_require_both_classes():
    a, b = examples("A"), examples("B")
    a_key, b_yes, b_no = (id(a), 1), (id(b), 1), (id(b), 2)
    labels = {a_key: False, b_yes: True, b_no: False}
    first = visual_estimates([a, b], labels)
    assert first[a_key].total == 1
    assert first[b_yes].total is None
    labels[a_key] = True
    assert visual_estimates([a, b], labels)[a_key] == first[a_key]
    shape = visual_shape_estimates([a, b], labels)
    labels[a_key] = False
    assert visual_shape_estimates([a, b], labels)[a_key] == shape[a_key]
    assert shape[a_key].total is not None
    assert shape[b_yes].total is None
    assert "1 Y, 0 N" in shape[b_yes].unavailable_reason
    assert "No manual labels loaded" in visual_estimates([a, b], {})[a_key].unavailable_reason
    assert "No manual labels loaded" in visual_shape_estimates([a, b], {})[a_key].unavailable_reason
    assert path_image(a, replace(a.trials[0], trajectory=[])) is None
    with pytest.raises(ValueError, match="multiplier"):
        visual_estimates([a, b], labels, distance_multiplier=0)


def test_clutch_section_upload_selection_and_focused_playback(monkeypatch):
    a, b = examples("A"), examples("B")
    viewer = NotebookViewer()
    viewer._add_sessions([a, b])
    assert viewer.clutch_table not in viewer.session_widget.children
    assert viewer.clutch_table in viewer.clutch_widget.children
    assert "clutch-highlight" not in viewer._cursor_path_controls["A"].output.value
    monkeypatch.setattr("colab_session_viewer.app._uploads", lambda _: [(
        "labels.csv", b"Participant,Test,Target,Clutch?\nA,1,1,Y\nA,1,2,N\nB,1,1,Y\nB,1,2,N\n",
    )])
    viewer._load_clutch_labels(None)
    assert "Loaded 4 manual labels" in viewer.clutch_status.value
    viewer.clutch_method.value = "visual"
    assert "Classifier input" in viewer.clutch_plot.value
    assert "clutch-highlight" not in viewer.clutch_plot.value
    assert "&quot;show_clutches&quot;: false" in viewer.clutch_playback.value
    assert "TP 2" in viewer.clutch_results.value
    viewer.clutch_participant.value = "A"
    viewer.clutch_trial.value = 2
    assert "Target 2:" in viewer.clutch_plot.value
    assert "&quot;selected_trial&quot;: 1" in viewer.clutch_playback.value
    assert "&quot;zoom_to_trial&quot;: true" in viewer.clutch_playback.value
    viewer.clutch_method.value = "rules"
    assert "Classifier input" not in viewer.clutch_plot.value
    assert "&quot;show_clutches&quot;: true" in viewer.clutch_playback.value
    viewer.clutch_method.value = "visual_shape"
    assert "Visual shape model" in viewer.clutch_results.value
    assert "Classifier input" in viewer.clutch_plot.value
    assert "clutch-highlight" not in viewer.clutch_plot.value


def test_selecting_labels_trains_visual_methods_and_explains_unavailable():
    a, b = examples("A"), examples("B")
    viewer = NotebookViewer()
    viewer._add_sessions([a, b])
    viewer.clutch_method.value = "visual"
    assert "No manual labels loaded" in viewer.clutch_status.value
    assert "No manual labels loaded" in viewer.clutch_results.value
    assert "No manual labels loaded" in viewer.clutch_plot.value
    content = b"Participant,Test,Target,Clutch?\nA,1,1,Y\nA,1,2,N\nB,1,1,Y\nB,1,2,N\n"
    viewer.clutch_labels_upload.value = ({
        "name": "labels.csv", "type": "text/csv", "size": len(content),
        "last_modified": datetime.now(timezone.utc), "content": memoryview(content),
    },)
    assert "Loaded 4 manual labels" in viewer.clutch_status.value
    assert "TP 2" in viewer.clutch_results.value
    assert viewer._clutch_estimates[(id(a), 1)].total == 1
