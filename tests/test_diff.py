from app.diffutil import char_diff, diff_blocks


def test_char_diff_marks_changes():
    left, right = char_diff("今天天气很好", "今天天气不错")
    assert "<del>" in left and "<ins>" in right


def test_diff_blocks_pairs_paragraphs():
    a = "第一段。\n\n第二段。"
    b = "第一段。\n\n第二段改了。"
    blocks = diff_blocks(a, b)
    assert len(blocks) == 2
    assert blocks[0]["type"] == "same"
    assert blocks[1]["type"] == "mod"


def test_diff_blocks_handles_extra_paragraphs():
    a = "只有一段。"
    b = "第一段。\n\n第二段。"
    types = [b["type"] for b in diff_blocks(a, b)]
    assert "ins" in types


def test_diff_escapes_html():
    left, right = char_diff("<script>", "&amp;")
    assert "<script>" not in left