"""Tests for Document anchor-editing methods and append_to_stroke."""
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from brush_watermark.models import Settings, Stroke


# ---------------------------------------------------------------------------
# Helpers — test the lower-level document methods without a real image file
# ---------------------------------------------------------------------------

def _make_doc(tmp_path: Path):
    """Return a Document backed by a tiny 10×10 JPEG."""
    from PIL import Image
    img_path = tmp_path / "test.jpg"
    Image.new("RGB", (10, 10), (128, 128, 128)).save(img_path)
    from brush_watermark.services.document import Document
    return Document(img_path, Settings())


def _stroke(pts, brush_size=50, opacity=50):
    pts = list(pts)
    return Stroke(
        name="S",
        points=list(pts),
        anchors=list(pts),
        brush_size=brush_size,
        opacity=opacity,
    )


class TestAppendToStroke:
    def test_extends_stroke_points(self, tmp_path):
        doc = _make_doc(tmp_path)
        s = _stroke([(0, 0), (10, 0)])
        doc.strokes.append(s)
        doc.append_to_stroke(0, [(20, 0), (30, 0)])
        assert doc.strokes[0].points[-1] == (30, 0)
        assert doc.strokes[0].points[0] == (0, 0)

    def test_no_op_on_invalid_index(self, tmp_path):
        doc = _make_doc(tmp_path)
        s = _stroke([(0, 0), (10, 0)])
        doc.strokes.append(s)
        original_len = len(s.points)
        doc.append_to_stroke(99, [(20, 0)])  # out of range, must not raise
        assert len(doc.strokes[0].points) == original_len

    def test_simplifies_duplicates_at_join(self, tmp_path):
        doc = _make_doc(tmp_path)
        # Same point repeated — simplify should collapse
        s = _stroke([(0, 0), (100, 0)], brush_size=50)
        doc.strokes.append(s)
        doc.append_to_stroke(0, [(100, 0), (100, 0), (100, 0), (200, 0)])
        pts = doc.strokes[0].points
        # Should not have triple repetitions of (100,0)
        x_vals = [p[0] for p in pts]
        assert x_vals.count(100) <= 2


class TestMoveAnchor:
    def test_moves_to_new_position(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (50, 0), (100, 0)]))
        doc.move_anchor(0, 1, (50, 25))
        assert doc.strokes[0].anchors[1] == (50, 25)

    def test_rebuilds_curve_through_moved_anchor(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (50, 0), (100, 0)]))
        doc.move_anchor(0, 1, (50, 40))
        pts = doc.strokes[0].points
        # Endpoints stay put; the curve now bulges toward the moved anchor.
        assert pts[0] == (0, 0)
        assert pts[-1] == (100, 0)
        assert max(y for _, y in pts) > 0

    def test_ignores_out_of_range_anchor(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (10, 0)]))
        doc.move_anchor(0, 99, (5, 5))  # must not raise
        assert doc.strokes[0].anchors == [(0, 0), (10, 0)]

    def test_ignores_out_of_range_stroke(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.move_anchor(5, 0, (0, 0))  # no strokes at all, must not raise


class TestInsertAnchor:
    def test_inserts_between_two_points(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (100, 0)]))
        doc.insert_anchor(0, 0, (50, 0))
        anchors = doc.strokes[0].anchors
        assert len(anchors) == 3
        assert anchors[1] == (50, 0)

    def test_does_not_insert_beyond_last_segment(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (10, 0)]))
        doc.insert_anchor(0, 5, (99, 99))  # segment index 5 doesn't exist
        assert len(doc.strokes[0].anchors) == 2

    def test_ignores_out_of_range_stroke(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.insert_anchor(0, 0, (0, 0))  # no strokes, must not raise


class TestDeleteAnchor:
    def test_removes_middle_point(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (50, 50), (100, 0)]))
        doc.delete_anchor(0, 1)
        assert doc.strokes[0].anchors == [(0, 0), (100, 0)]

    def test_refuses_to_delete_below_two_points(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (10, 0)]))
        doc.delete_anchor(0, 0)
        assert len(doc.strokes[0].anchors) == 2

    def test_ignores_out_of_range(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (10, 0), (20, 0)]))
        doc.delete_anchor(0, 99)  # bad index, must not raise
        assert len(doc.strokes[0].anchors) == 3


class TestFinalizeStrokePoints:
    def test_simplifies_only_no_excessive_expansion(self, tmp_path):
        doc = _make_doc(tmp_path)
        # Chaikin would multiply the number of points; simplified output should be smaller
        raw = [(i * 5, 0) for i in range(20)]
        result = doc.finalize_stroke_points(raw, brush_size=50)
        # simplify with min_dist=0.5 keeps all 20; with larger brush we collapse some
        assert len(result) >= 2
        assert result[0] == raw[0]
        assert result[-1] == raw[-1]

    def test_returns_at_least_two_for_valid_input(self, tmp_path):
        doc = _make_doc(tmp_path)
        pts = [(0, 0), (500, 0)]
        assert len(doc.finalize_stroke_points(pts, 100)) >= 2


class TestDirtyFlag:
    def test_starts_clean(self, tmp_path):
        doc = _make_doc(tmp_path)
        assert doc.dirty is False

    def test_add_stroke_marks_dirty(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.add_stroke([(0, 0), (10, 0)], 50, 50, "normal", "#ffffff", 0, 1, False, 5)
        assert doc.dirty is True

    def test_move_anchor_marks_dirty(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (50, 0), (100, 0)]))
        assert doc.dirty is False
        doc.move_anchor(0, 1, (50, 25))
        assert doc.dirty is True

    def test_move_anchor_out_of_range_does_not_mark_dirty(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (10, 0)]))
        doc.move_anchor(0, 99, (5, 5))
        assert doc.dirty is False

    def test_erase_marks_dirty(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.add_erase_to_mask(5, 5)
        assert doc.dirty is True

    def test_delete_selected_stroke_marks_dirty(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (10, 0)]))
        doc.selected_stroke_index = 0
        doc.delete_selected_stroke()
        assert doc.dirty is True

    def test_clear_all_marks_dirty_only_if_there_was_something(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.clear_all()
        assert doc.dirty is False
        doc.strokes.append(_stroke([(0, 0), (10, 0)]))
        doc.clear_all()
        assert doc.dirty is True


class TestLoadDocuments:
    def _jpg(self, tmp_path: Path, name: str) -> Path:
        from PIL import Image
        path = tmp_path / name
        Image.new("RGB", (10, 10), (128, 128, 128)).save(path)
        return path

    def test_collects_errors_instead_of_raising(self, tmp_path):
        from brush_watermark.services.document import load_documents
        good = self._jpg(tmp_path, "good.jpg")
        missing = tmp_path / "missing.jpg"
        corrupt = tmp_path / "corrupt.jpg"
        corrupt.write_text("not an image")

        docs, errors = load_documents([good, missing, corrupt], Settings())

        assert [doc.image_path for doc in docs] == [good]
        assert len(errors) == 2
        assert errors[0].startswith("missing.jpg:")
        assert errors[1].startswith("corrupt.jpg:")

    def test_each_doc_gets_its_own_settings_copy(self, tmp_path):
        from brush_watermark.services.document import load_documents
        settings = Settings()
        docs, _ = load_documents(
            [self._jpg(tmp_path, "a.jpg"), self._jpg(tmp_path, "b.jpg")], settings
        )
        assert docs[0].settings is not docs[1].settings
        assert docs[0].settings is not settings

    def test_duplicate_paths_open_once(self, tmp_path):
        from brush_watermark.services.document import load_documents
        path = self._jpg(tmp_path, "a.jpg")
        docs, errors = load_documents([path, tmp_path / "." / "a.jpg"], Settings())
        assert len(docs) == 1
        assert errors == []


class TestStrokeVisibility:
    def test_set_stroke_visible_marks_dirty_on_change(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (10, 0)]))
        doc.dirty = False
        doc.set_stroke_visible(0, False)
        assert doc.strokes[0].visible is False and doc.dirty is True

    def test_set_stroke_visible_no_change_keeps_clean(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.strokes.append(_stroke([(0, 0), (10, 0)]))
        doc.dirty = False
        doc.set_stroke_visible(0, True)
        assert doc.dirty is False

    def test_set_stroke_visible_ignores_bad_index(self, tmp_path):
        doc = _make_doc(tmp_path)
        doc.set_stroke_visible(3, False)
        assert doc.strokes == []

    def test_stroke_meta_text(self, tmp_path):
        doc = _make_doc(tmp_path)
        stroke = _stroke([(0, 0), (100, 0)], opacity=19)
        stroke.blend_mode = "soft_light"
        assert doc.stroke_meta_text(stroke) == "100 px · Soft light · 19%"
        stroke.repeat_text = True
        assert doc.stroke_meta_text(stroke).endswith(" · repeat")


def test_icc_profile_is_read_for_saving(tmp_path):
    from PIL import Image, ImageCms

    from brush_watermark.models import Settings
    from brush_watermark.services.document import load_documents

    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    path = tmp_path / "profile.jpg"
    Image.new("RGB", (64, 48), (90, 120, 150)).save(path, icc_profile=profile)
    docs, errors = load_documents([path], Settings())
    assert not errors
    assert docs[0].icc_profile == profile
