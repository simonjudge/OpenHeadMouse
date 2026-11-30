import base64
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from html.parser import HTMLParser

import numpy as np
import pytest

from colab_session_viewer.app import NotebookViewer
from colab_session_viewer.cursor_paths import (
    _episode_paths, cursor_path_plot, format_target_selection, numbered_targets, parse_target_selection,
)
from colab_session_viewer.data import Session, fitts_screen_dimensions
from fitts_law.results import TrialResult


def trial(index, *, path=True, host=None):
    return TrialResult(
        condition_label="A", block_type="circle", amplitude_px=100, width_px=20,
        start_pos=(10, 10), target_pos=(110, 10), click_pos=(109, 11),
        start_time=index, end_time=index + 0.5, movement_time_s=0.5,
        hit=True, trial_index=index, trajectory=[[0, 10, 10], [.4, 80, 9]] if path else [],
        start_host_time=None if host is None else host + index,
    )


def session(participant="P", name="Test", size=(200, 100), count=3, host=None):
    return Session(
        participant, name, trials=[trial(i, path=i != 1, host=host) for i in range(count)],
        metadata={"screen_width_px": size[0], "screen_height_px": size[1]},
        fitts_filename=name + ".json",
    )


def extract(markup):
    encoded = re.search(r'data:image/svg\+xml;base64,([^"]+)', markup).group(1)
    return ET.fromstring(base64.b64decode(encoded))


def test_plot_numbers_targets_across_files_with_exclusion_and_downloadable_svg():
    first, second = session(), session(name="Second")
    markup = cursor_path_plot([first, second], [2, 3, 5, 6], 1)
    root = extract(markup)
    ns = {"s": "http://www.w3.org/2000/svg"}
    titles = [el.text for el in root.findall(".//s:g/s:title", ns)]
    assert titles == ["Target 2 (Test, file target 2) - hit", "Target 3 (Test, file target 3) - hit",
                      "Target 5 (Second, file target 2) - hit", "Target 6 (Second, file target 3) - hit"]
    assert "targets 2-3, 5-6" in root.attrib["aria-label"]
    lines = root.findall(".//s:polyline", ns)
    assert len(lines) == 4
    assert len(lines[0].attrib["points"].split()) == 1
    assert len(lines[1].attrib["points"].split()) == 3
    assert lines[0].attrib["stroke"] != lines[1].attrib["stroke"]
    assert 'download="cumulative_cursor_paths_P.svg"' in markup
    assert "Test.json" in markup and "Second.json" in markup
    assert "No retained Fitts targets" in cursor_path_plot([first, second], [1, 4], 1)


def test_two_twelve_target_tests_give_targets_one_to_twenty_four_in_recording_order():
    later, earlier = session(name="Later", count=12, host=500), session(name="Earlier", count=12, host=100)
    numbered = numbered_targets([later, earlier], 0)
    assert [n for n, *_ in numbered] == list(range(1, 25))
    assert [(s.name, f) for _, s, f, _, _ in numbered][11:13] == [("Earlier", 12), ("Later", 1)]
    titles = "".join(extract(cursor_path_plot([later, earlier], range(1, 25), 0)).itertext())
    assert "Target 13 (Later, file target 1)" in titles and "Target 24 (Later, file target 12)" in titles


def test_target_selection_parsing_and_formatting():
    assert parse_target_selection("1-12", 24) == list(range(1, 13))
    assert parse_target_selection(" 1, 2 ,24 ", 24) == [1, 2, 24]
    assert parse_target_selection("3–5; 4, 9", 24) == [3, 4, 5, 9]
    assert parse_target_selection("", 3) == parse_target_selection("All", 3) == [1, 2, 3]
    for bad in ("a", "5-2", "0", "25", "1-30", ",", "1-2-3"):
        with pytest.raises(ValueError):
            parse_target_selection(bad, 24)
    assert format_target_selection([9, 1, 2, 3, 7, 10]) == "1-3, 7, 9-10"


def test_different_and_estimated_screens_are_separate_and_proportional():
    first = session()
    second = session(name="Two", size=(400, 400))
    missing = session(name="No metadata", size=(None, None))
    assert fitts_screen_dimensions(first) == (200, 100, False)
    assert fitts_screen_dimensions(missing)[2]
    root = extract(cursor_path_plot([first, second, missing], range(1, 10), 0))
    ns = {"s": "http://www.w3.org/2000/svg"}
    rects = root.findall("./s:rect", ns)[1:]
    assert len(rects) == 3
    assert float(rects[0].attrib["width"]) / float(rects[0].attrib["height"]) == pytest.approx(2)
    assert float(rects[1].attrib["width"]) / float(rects[1].attrib["height"]) == pytest.approx(1)
    markup = cursor_path_plot([first, second, missing], range(1, 10), 0)
    assert "estimated from recording" in markup
    assert markup.index("</svg>") < markup.index(">Download image") < markup.index("Screen 200 x 100")
    assert "Screen " not in "".join(root.itertext())


def test_labels_are_escaped_and_invalid_ranges_rejected():
    item = session(participant="<P>", name='A <script> "quoted"')
    root = extract(cursor_path_plot([item], [1], 0))
    assert "<P>" in root.attrib["aria-label"]
    assert "<script>" in "".join(root.itertext())
    with pytest.raises(ValueError, match="Target selection"):
        cursor_path_plot([item], [], 0)
    with pytest.raises(ValueError, match="one participant"):
        cursor_path_plot([item, session("Q")], [1, 2], 0)


def test_clip_paths_are_unique_between_participants():
    ns = {"s": "http://www.w3.org/2000/svg"}
    p = extract(cursor_path_plot([session("P")], [1, 2, 3], 0))
    q = extract(cursor_path_plot([session("Q")], [1, 2, 3], 0))
    p_id = p.find(".//s:clipPath", ns).attrib["id"]
    q_id = q.find(".//s:clipPath", ns).attrib["id"]
    assert p_id != q_id
    assert p.find(f'.//s:g[@clip-path="url(#{p_id})"]', ns) is not None
    assert q.find(f'.//s:g[@clip-path="url(#{q_id})"]', ns) is not None


def test_participant_text_controls_stepping_and_exclusions_are_independent():
    viewer = NotebookViewer()
    viewer._add_sessions([session(), session("Q", "Other", count=2)])
    assert viewer.session_widget.children.index(viewer.table) < viewer.session_widget.children.index(viewer.cursor_paths)
    p, q = viewer._cursor_path_controls["P"], viewer._cursor_path_controls["Q"]
    assert (p.text.value, q.text.value) == ("1-3", "1-2")
    original_q = q.output.value
    p.text.value = "2-3"
    assert "Target 1 " not in p.output.value
    assert "Target 2 (Test" in p.output.value
    assert q.output.value == original_q
    p.text.value = "1,x"
    assert "Cannot draw cursor paths" in p.output.value and q.output.value == original_q
    p.text.value = "2-3"
    viewer.exclude_targets.value = 2
    assert p.text.value == "2-3"
    assert "Target 2 " not in p.output.value
    assert "Target 3 (Test" in p.output.value
    assert "No retained Fitts targets" in q.output.value
    viewer._add_sessions([session(name="Third", count=5)])
    assert p.text.value == "2-3"
    p.show_all.click()
    assert p.text.value == "1-8"
    assert "Target 8 (Third, file target 5)" in p.output.value
    p.up.click()
    assert p.text.value == "3"
    p.up.click()
    assert p.text.value == "6"
    p.up.click(); p.up.click(); p.up.click()
    assert p.text.value == "8"
    assert "Target 8 (Third" in p.output.value and "Target 7 " not in p.output.value
    p.down.click()
    assert p.text.value == "7"
    p.text.value = "1-3"
    p.down.click()
    assert p.text.value == "3"


def test_clutch_highlights_match_playback_intervals_and_clip_to_the_episode():
    from colab_session_viewer.data import playback_payload
    from tests.test_fitts_clutch import META, onscreen_trial, samples, trial as edge_trial

    item = Session("P", "Clutches", trials=[edge_trial(), onscreen_trial()],
                   samples=samples(), metadata=META, fitts_filename="clutches.json")
    root = extract(cursor_path_plot([item], [1, 2], 0))
    ns = {"s": "http://www.w3.org/2000/svg"}
    highlights = [line for line in root.findall(".//s:polyline", ns)
                  if "clutch-highlight" in line.attrib.get("class", "")]
    assert [line.attrib["class"] for line in highlights] == [
        "clutch-highlight clutch-offscreen", "clutch-highlight clutch-onscreen",
    ]
    payload = playback_payload(item)
    for line, trial_index, kind, endpoints in (
        (highlights[0], 0, "offscreen", [(0, 300), (30, 300)]),
        (highlights[1], 1, "onscreen", [(250, 300), (265, 300)]),
    ):
        start, end = payload["trials"][trial_index][kind + "_clutches"][0]
        assert (float(line.attrib["data-start"]), float(line.attrib["data-end"])) == (start, end)
        coords = np.array([point.split(",") for point in line.attrib["points"].split()], dtype=float)
        expected = np.array(endpoints) * (460 / 600) + [20, 45]
        np.testing.assert_allclose(coords[[0, -1]], expected, atol=.001)
        assert float(line.attrib["stroke-width"]) > 1.5
    assert len(root.findall(".//s:polyline", ns)) == 4
    assert "O: on-screen clutch" in "".join(root.itertext())
    assert "E: off-screen clutch" in "".join(root.itertext())
    assert "clutch-onscreen" not in cursor_path_plot([item], [1], 0)
    assert "clutch-offscreen" not in cursor_path_plot([item], [1, 2], 1)


def test_episode_paths_interpolate_endpoints_include_click_and_do_not_bridge_gaps():
    from tests.test_fitts_clutch import onscreen_trial

    item = replace(onscreen_trial(), trajectory=[
        [0, 100, 300], [.2, 200, 300], [1, 300, 300], [1.2, 400, 300],
    ], click_pos=(500, 300))
    segments = list(_episode_paths(item, .1, 1.1, .5))
    assert len(segments) == 2
    np.testing.assert_allclose(segments[0], [[150, 300], [200, 300]])
    np.testing.assert_allclose(segments[1], [[300, 300], [350, 300]])
    duplicate = replace(item, trajectory=[
        [0, 100, 300], [.2, 200, 300], [.2, 250, 300], [.4, 300, 300],
    ])
    first, second = _episode_paths(duplicate, 0, .4, .5)
    np.testing.assert_allclose(first, [[100, 300], [200, 300]])
    np.testing.assert_allclose(second, [[250, 300], [300, 300]])
    with_click = replace(item, trajectory=[[1.6, 100, 300], [1.8, 200, 300]])
    segment, = _episode_paths(with_click, 1.8, 2, .5)
    np.testing.assert_allclose(segment, [[200, 300], [500, 300]])


def test_clutch_highlights_refresh_with_controls_without_mutating_paths():
    from tests.test_fitts_clutch import META, onscreen_trial, trial as edge_trial

    item = Session("P", "Cursor only", trials=[onscreen_trial()], metadata=META, fitts_filename="cursor.json")
    viewer = NotebookViewer()
    viewer._add_sessions([item])
    control = viewer._cursor_path_controls["P"]
    assert "clutch-highlight" not in control.output.value
    assert "clutch-onscreen" in viewer.clutch_plot.value
    assert "clutch-offscreen" not in viewer.clutch_plot.value
    original = [point[:] for point in item.trials[0].trajectory]
    viewer.clutch_controls["onscreen_retreat_px"].value = 76
    assert "clutch-onscreen" not in viewer.clutch_plot.value
    viewer._reset_clutch_settings(None)
    assert "clutch-onscreen" in viewer.clutch_plot.value
    assert item.trials[0].trajectory == original
    unavailable = replace(edge_trial(), trajectory=[[0, 50, 300]] + edge_trial().trajectory[1:])
    empty = Session("P", "No head", trials=[unavailable], metadata=META, fitts_filename="no-head.json")
    assert "clutch-highlight clutch-" not in cursor_path_plot([empty], [1], 0)


class ClassificationReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.details = False
        self.open = False
        self.rows = []
        self.cells = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "details" and attrs.get("class") == "cursor-clutch-classifications":
            self.details = True
            self.open = "open" in attrs
        elif self.details and tag == "tr":
            self.cells = []
        elif self.details and tag in ("td", "th"):
            self.cell = ""

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data

    def handle_endtag(self, tag):
        if self.details and tag in ("td", "th"):
            self.cells.append(self.cell)
            self.cell = None
        elif self.details and tag == "tr":
            self.rows.append(self.cells)
            self.cells = None
        elif self.details and tag == "details":
            self.details = False


def test_target_table_reports_all_classifications_and_exclusions():
    from tests.test_fitts_clutch import META, onscreen_trial, samples, trial as edge_trial

    edge = edge_trial()
    onscreen = onscreen_trial()
    no_clutch = replace(onscreen, trajectory=[[0, 100, 300], [.2, 200, 300], [.4, 300, 300]],
                        click_pos=(300, 300))
    missing = replace(onscreen, trajectory=[])
    first = Session("P", "Test <1>", trials=[edge, onscreen, no_clutch, missing],
                    samples=samples(), metadata=META, fitts_filename="first.json")
    cursor_only = Session("P", "Test 2", trials=[replace(onscreen), replace(no_clutch)],
                          metadata=META, fitts_filename="second.json")
    markup = cursor_path_plot([first, cursor_only], [2], 1, excluded_trial_ids={id(onscreen)})
    parser = ClassificationReader()
    parser.feed(markup)
    assert not parser.open
    assert parser.rows[1:] == [
        ["1", "Test <1>", "1", "No", "First-target exclusion", "0", "1", "Yes"],
        ["2", "Test <1>", "2", "Yes", "Review exclusion", "1", "0", "Yes"],
        ["3", "Test <1>", "3", "No", "Included", "0", "0", "No"],
        ["4", "Test <1>", "4", "No", "Included", "Unavailable", "Unavailable", "Unavailable"],
        ["5", "Test 2", "1", "No", "First-target exclusion", "1", "Unavailable", "Yes"],
        ["6", "Test 2", "2", "No", "Included", "0", "Unavailable", "Unavailable"],
    ]
    assert markup.index("</svg>") < markup.index("Calculated clutch classification by target")
    assert "&lt;1&gt;" in markup
    parser = ClassificationReader()
    parser.feed(cursor_path_plot([first], [1], 1))
    assert len(parser.rows) == 5


def test_target_table_refreshes_with_detector_settings_and_target_selection():
    from tests.test_fitts_clutch import META, onscreen_trial
    from tests.test_colab_selection_stats import csv_rows

    item = Session("P", "test", trials=[onscreen_trial()], metadata=META, fitts_filename="test.json")
    viewer = NotebookViewer()
    viewer._add_sessions([item])
    def row():
        return csv_rows(viewer.clutch_results.value, "clutch_classifications.csv")[0]

    assert (row()["statistics_status"], row()["onscreen_episodes"], row()["predicted"]) == ("Included", "1", "Y")
    viewer.clutch_controls["onscreen_retreat_px"].value = 76
    assert (row()["statistics_status"], row()["onscreen_episodes"], row()["predicted"]) == ("Included", "0", "Unavailable")
    viewer._target_review_changed(id(item.trials[0]), False)
    assert (row()["statistics_status"], row()["onscreen_episodes"], row()["predicted"]) == ("Excluded", "0", "Unavailable")
