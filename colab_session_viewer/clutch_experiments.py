"""Experimental target-level clutch classifiers for notebook review."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from colab_session_viewer.data import fitts_screen_dimensions
from fitts_law.clutch import _cursor_runs, clutch_episodes, onscreen_episodes, total_clutch_counts
from fitts_law.results import FittsStats


@dataclass(frozen=True)
class Estimate:
    total: int | None
    edge: list | None = None
    onscreen: list | None = None
    image_distance_ratio: float | None = None
    shape_score: float | None = None
    unavailable_reason: str | None = None


def read_labels(name, content, sessions):
    """Read participant, session/test, file-local target and Y/N manual labels."""
    suffix = name.lower().rsplit(".", 1)[-1]
    if suffix == "xlsx":
        from openpyxl import load_workbook

        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            rows = list(workbook.active.values)
        finally:
            workbook.close()
    elif suffix == "csv":
        rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig"), newline="")))
    else:
        raise ValueError("Manual labels must be an .xlsx or .csv file")
    if not rows:
        raise ValueError("The manual label file is empty")
    headers = [str(value or "").strip().lower() for value in rows[0]]
    def column(*names):
        matches = [index for index, value in enumerate(headers) if value in names]
        if len(matches) != 1:
            raise ValueError(f"Expected one column named {' or '.join(names)}")
        return matches[0]
    participant_col = column("participant")
    session_col = column("session", "test")
    target_col = column("target")
    label_col = column("clutch?", "clutch", "label")
    labels = {}
    for row_number, row in enumerate(rows[1:], 2):
        if not any(value is not None and str(value).strip() for value in row):
            continue
        def value(index):
            return str(row[index]).strip() if index < len(row) and row[index] is not None else ""
        participant, session_name, target, label = (
            value(participant_col), value(session_col), value(target_col), value(label_col).upper()
        )
        if label not in ("Y", "N"):
            raise ValueError(f"Row {row_number}: clutch label must be Y or N, not {label!r}")
        if re.fullmatch(r"\d+(?:\.0+)?", session_name):
            session_name = f"Test {int(float(session_name))}"
        test_number = re.fullmatch(r"test\s+(\d+)", session_name, re.IGNORECASE)
        matches = [s for s in sessions if s.participant.casefold() == participant.casefold()
                   and (s.name.casefold() == session_name.casefold()
                        or test_number and re.search(
                            rf"(?<!\w)test\s*{test_number.group(1)}(?!\d)", s.name, re.IGNORECASE))]
        if len(matches) != 1:
            raise ValueError(f"Row {row_number}: participant/session {participant!r} / {session_name!r} "
                             "does not match exactly one imported session")
        if not re.fullmatch(r"\d+(?:\.0+)?", target):
            raise ValueError(f"Row {row_number}: target must be a positive file-local number")
        number = int(float(target))
        if not 1 <= number <= len(matches[0].trials):
            raise ValueError(f"Row {row_number}: target {number} is outside the imported session")
        key = (id(matches[0]), number)
        if key in labels:
            raise ValueError(f"Row {row_number}: duplicate participant/session/target")
        labels[key] = label == "Y"
    if not labels:
        raise ValueError("The manual label file contains no target labels")
    return labels


def rule_estimates(sessions, settings, *, require_faster_return=True):
    estimates = {}
    for session in sessions:
        edge = clutch_episodes(session.trials, session.samples, session.metadata, settings)
        onscreen = onscreen_episodes(
            session.trials, session.metadata, settings, offscreen=edge,
            require_faster_return=require_faster_return,
        )
        counts = total_clutch_counts(
            [None if value is None else len(value) for value in edge],
            [None if value is None else len(value) for value in onscreen],
        )
        for index, (total, e, o) in enumerate(zip(counts, edge, onscreen), 1):
            estimates[(id(session), index)] = Estimate(total, e, o)
    return estimates


def _local_run(run, target, click, initial_axis, radius, retreat, opposition):
    """Find non-overlapping candidate intervals in chronological search order."""
    episodes = []
    search_from = 0
    while search_from + 2 < len(run):
        found = None
        for a in range(search_from, len(run) - 2):
            if (target - run[a, 1:]) @ initial_axis < -radius:
                continue
            axis = click - run[a, 1:]
            length = np.linalg.norm(axis)
            if length == 0:
                continue
            projection = (run[a:, 1:] - run[a, 1:]) @ (axis / length)
            for b in np.flatnonzero(projection <= -retreat):
                if b == 0 or a + b >= len(run) - 1:
                    continue
                away = run[a + b, 1:] - run[a, 1:]
                for c in np.flatnonzero(projection[b + 1:] >= 0) + b + 1:
                    back = run[a + c, 1:] - run[a + b, 1:]
                    dot = -np.dot(away, back)
                    if dot > 0 and dot >= opposition * np.linalg.norm(away) * np.linalg.norm(back):
                        found = (a, a + c)
                        break
                if found is not None:
                    break
            if found is not None:
                break
        if found is None:
            break
        a, c = found
        episodes.append((float(run[a, 0]), float(run[c, 0])))
        search_from = c
    return episodes


def local_direction_estimates(sessions, settings, *, retreat_px=100.0):
    """Experimental click-directed candidates and target-plane-guarded edge episodes."""
    if not np.isfinite(retreat_px) or retreat_px <= 0:
        raise ValueError("Local retreat threshold must be finite and positive")
    estimates = {}
    for session in sessions:
        edge_episodes = clutch_episodes(session.trials, session.samples, session.metadata, settings)
        headmouse = str(session.metadata.get("access_method") or "").replace(" ", "").lower() in {
            "headmouse", "openheadmouse",
        }
        for index, (trial, edge) in enumerate(zip(session.trials, edge_episodes), 1):
            prepared = _cursor_runs(trial, settings) if headmouse else None
            onscreen = None
            direction = None
            target = np.asarray(trial.target_pos, dtype=float)
            click = np.asarray(trial.click_pos, dtype=float)
            valid_target = (target.shape == (2,) and np.isfinite(target).all()
                            and np.isfinite(trial.width_px) and trial.width_px > 0)
            valid_click = click.shape == (2,) and np.isfinite(click).all()
            if trial.trajectory and valid_target:
                first = np.asarray(trial.trajectory[0][1:], dtype=float)
                direction = target - first
                length = np.linalg.norm(direction)
                direction = direction / length if length > 0 else None
            if edge:
                if direction is None:
                    edge = None
                else:
                    points = np.asarray(trial.trajectory, dtype=float)
                    edge = [
                        (start, end) for start, end in edge
                        if (target - np.array([np.interp(start, points[:, 0], points[:, axis])
                                               for axis in (1, 2)])) @ direction >= -trial.width_px / 2
                    ]
            if prepared is not None and direction is not None and valid_click:
                _, runs = prepared
                onscreen = [episode for run in runs for episode in _local_run(
                    run, target, click, direction, trial.width_px / 2,
                    retreat_px, settings.onscreen_opposition,
                )]
                if edge is not None:
                    onscreen = [(a, b) for a, b in onscreen
                                if not any(a < d and b > c for c, d in edge)]
            total = total_clutch_counts(
                [None if edge is None else len(edge)],
                [None if onscreen is None else len(onscreen)],
            )[0]
            estimates[(id(session), index)] = Estimate(total, edge, onscreen)
    return estimates


def path_image(session, trial, size=128):
    """Render the classifier's fixed-size, cursor-only screen plot."""
    if len(trial.trajectory) < 2:
        return None
    width, height, _ = fitts_screen_dimensions(session)
    scale = min((size - 12) / width, (size - 12) / height)
    offset = ((size - width * scale) / 2, (size - height * scale) / 2)
    def point(p):
        return tuple(round(offset[i] + p[i] * scale) for i in range(2))
    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((point((0, 0)), point((width, height))), outline=(100, 100, 100))
    points = [point(p) for p in FittsStats.path_points(trial)]
    draw.line(points, fill=(0, 70, 190), width=2)
    x, y = point(trial.target_pos)
    radius = max(2, round(trial.width_px * scale / 2))
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=(200, 30, 30), width=1)
    x, y = points[0]
    draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(0, 130, 0))
    x, y = point(trial.click_pos)
    draw.line((x - 2, y - 2, x + 2, y + 2), fill=(0, 0, 0))
    draw.line((x - 2, y + 2, x + 2, y - 2), fill=(0, 0, 0))
    return image


def _training_reason(labels, training):
    if not labels:
        return "No manual labels loaded; select a CSV or XLSX label file."
    positive = sum(labels[key] for key in training)
    negative = len(training) - positive
    return (f"Training needs usable labelled paths from other participants in both classes "
            f"(available: {positive} Y, {negative} N).")


def visual_estimates(sessions, labels, *, distance_multiplier=1.0):
    """Compare nearest labelled Y/N images, excluding the evaluated participant."""
    if not np.isfinite(distance_multiplier) or distance_multiplier <= 0:
        raise ValueError("Visual distance multiplier must be finite and positive")
    images, owners = {}, {}
    for session in sessions:
        for index, trial in enumerate(session.trials, 1):
            key = (id(session), index)
            image = path_image(session, trial)
            if image is not None:
                images[key] = np.asarray(image, dtype=np.float32).reshape(-1) / 255.0
                owners[key] = session.participant.casefold()
    estimates = {}
    for session in sessions:
        training = [key for key in labels if key in images and owners[key] != session.participant.casefold()]
        has_both = {labels[key] for key in training} == {False, True}
        for index, _ in enumerate(session.trials, 1):
            key = (id(session), index)
            if key not in images:
                estimates[key] = Estimate(None, unavailable_reason="Cursor path has fewer than two samples.")
                continue
            if not has_both:
                estimates[key] = Estimate(None, unavailable_reason=_training_reason(labels, training))
                continue
            distances = [(labels[candidate], float(np.mean((images[key] - images[candidate]) ** 2)))
                         for candidate in training]
            positive = min(distance for label, distance in distances if label)
            negative = min(distance for label, distance in distances if not label)
            ratio = positive / negative if negative else None
            estimates[key] = Estimate(int(positive <= distance_multiplier * negative),
                                      image_distance_ratio=ratio)
    return estimates


def _shape_features(image):
    pixels = np.asarray(image, dtype=np.int16)
    red, green, blue_channel = pixels[:, :, 0], pixels[:, :, 1], pixels[:, :, 2]
    blue = (blue_channel > red + 40) & (blue_channel > green + 40) & (red < 100)
    y, x = np.where(blue)
    if len(x) < 2:
        return None
    padded = np.pad(blue.astype(int), 1)
    neighbours = sum(padded[1 + dy:1 + dy + blue.shape[0], 1 + dx:1 + dx + blue.shape[1]]
                     for dy in (-1, 0, 1) for dx in (-1, 0, 1)) - blue
    x_span, y_span = np.ptp(x), np.ptp(y)
    correlation = float(np.corrcoef(x, y)[0, 1]) if np.std(x) and np.std(y) else 0.0
    markers = ((red > 150) & (green < 90) & (blue_channel < 90),
               (green > 80) & (red < 40) & (blue_channel < 40),
               (red < 40) & (green < 40) & (blue_channel < 40))
    centres = []
    for marker in markers:
        marker_y, marker_x = np.where(marker)
        if not len(marker_x):
            return None
        centres.append((float(marker_x.mean()), float(marker_y.mean())))
    (target_x, target_y), (start_x, start_y), (click_x, click_y) = centres
    return np.array([
        len(x), x_span, y_span, np.std(x), np.std(y), correlation,
        np.count_nonzero(neighbours[blue] >= 6), np.count_nonzero(neighbours[blue] <= 3),
        len(x) / (1 + x_span * y_span),
        target_x, target_y, start_x, start_y, click_x, click_y,
        np.hypot(target_x - start_x, target_y - start_y),
        np.hypot(target_x - click_x, target_y - click_y),
    ], dtype=float)


def visual_shape_estimates(sessions, labels):
    """Class-balanced regularised linear model of the rendered path shape."""
    features, owners, unavailable = {}, {}, {}
    for session in sessions:
        for index, trial in enumerate(session.trials, 1):
            key = (id(session), index)
            image = path_image(session, trial)
            feature = _shape_features(image) if image is not None else None
            if feature is not None:
                features[key] = feature
                owners[key] = session.participant.casefold()
            elif image is None:
                unavailable[key] = "Cursor path has fewer than two samples."
            else:
                unavailable[key] = "The path or a target, start or click marker is not visible in the model image."
    estimates = {}
    for session in sessions:
        training = [key for key in labels if key in features and owners[key] != session.participant.casefold()]
        if {labels[key] for key in training} != {False, True}:
            estimates.update({(id(session), index): Estimate(
                None, unavailable_reason=unavailable.get((id(session), index), _training_reason(labels, training)))
                              for index in range(1, len(session.trials) + 1)})
            continue
        x = np.array([features[key] for key in training])
        y = np.array([labels[key] for key in training], dtype=float)
        mean, scale = x.mean(axis=0), x.std(axis=0)
        scale[scale == 0] = 1
        x = np.column_stack((np.ones(len(x)), (x - mean) / scale))
        weights = np.where(y, .5 / y.sum(), .5 / (len(y) - y.sum()))
        penalty = np.diag(np.r_[1e-8, np.full(x.shape[1] - 1, 1 / len(x))])
        coefficients = np.zeros(x.shape[1])
        for _ in range(60):
            logits = np.clip(x @ coefficients, -30, 30)
            probabilities = 1 / (1 + np.exp(-logits))
            gradient = x.T @ (weights * (probabilities - y)) + penalty @ coefficients
            hessian = x.T @ ((weights * probabilities * (1 - probabilities))[:, None] * x) + penalty
            try:
                update = np.linalg.solve(hessian, gradient)
            except np.linalg.LinAlgError as error:
                raise ValueError(f"Cannot fit visual shape model for participant {session.participant}") from error
            coefficients -= update
            if np.linalg.norm(update) < 1e-7:
                break
        else:
            raise ValueError(f"Visual shape model did not converge for participant {session.participant}")
        for index in range(1, len(session.trials) + 1):
            key = (id(session), index)
            if key not in features:
                estimates[key] = Estimate(None, unavailable_reason=unavailable[key])
                continue
            score = float(np.r_[1, (features[key] - mean) / scale] @ coefficients)
            estimates[key] = Estimate(int(score >= 0), shape_score=score)
    return estimates
