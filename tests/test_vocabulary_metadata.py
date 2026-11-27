from backend.adapters import vocabulary


def test_cefr_preserves_pos_references_and_does_not_grade_the_sense():
    result = vocabulary.vocabulary_evidence("friend", "en", "word")
    assert "A1" in result["reference"]["cefr_levels"]
    assert result["reference"]["cefr_entries"]
    assert all(entry["pos"] for entry in result["reference"]["cefr_entries"])
    assert "TUFS" in result["reference"]["cefr_note"]
    assert result["frequency"]["zipf"] > 0


def test_multiword_expression_never_inherits_component_frequency_or_cefr():
    result = vocabulary.vocabulary_evidence("on the same page", "en", "idiom")
    assert result["frequency"] is None
    assert result["reference"]["cefr_levels"] == []


def test_unlisted_form_has_no_invented_frequency_or_grade():
    result = vocabulary.vocabulary_evidence("zzznometadatatermzzz", "en", "word")
    assert result["frequency"] is None
    assert result["reference"]["cefr_levels"] == []


def test_japanese_and_korean_use_actual_headwords_without_inventing_cefr():
    for language, word in [("ja", "友達"), ("ko", "약속")]:
        result = vocabulary.vocabulary_evidence(word, language, "word")
        assert result["frequency"]["zipf"] > 0
        assert result["reference"]["cefr_levels"] == []


def test_missing_cefr_file_does_not_prevent_frequency_lookup(monkeypatch, tmp_path):
    monkeypatch.setattr(vocabulary, "CEFR_PATH", tmp_path / "missing.csv")
    result = vocabulary.vocabulary_evidence("friend", "en", "word")
    assert result["reference"]["cefr_levels"] == []
    assert result["frequency"] is not None
