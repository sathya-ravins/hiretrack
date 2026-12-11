from hiretrack.cv_diff import Segment, diff_words


def test_identical_text_is_one_equal_segment() -> None:
    assert diff_words("Python and SQL", "Python and SQL") == (
        [Segment("equal", "Python and SQL")],
        0,
        0,
    )


def test_changed_word_is_deleted_then_inserted() -> None:
    segments, added, removed = diff_words(
        "Built pipelines in Airflow.", "Built pipelines in Dagster."
    )
    assert segments == [
        Segment("equal", "Built pipelines in "),
        Segment("delete", "Airflow."),
        Segment("insert", "Dagster."),
    ]
    assert (added, removed) == (1, 1)


def test_joining_head_segments_rebuilds_the_new_text() -> None:
    base = "Data engineer\n- Cut batch time by a third\n- Led migration to dbt"
    head = (
        "Analytics engineer\n- Cut batch time from 3h to 2h\n- Led migration to dbt\n- Mentored two"
    )
    segments, added, removed = diff_words(base, head)
    assert "".join(s.text for s in segments if s.op != "delete") == head
    assert "".join(s.text for s in segments if s.op != "insert") == base
    assert added > 0
    assert removed > 0
