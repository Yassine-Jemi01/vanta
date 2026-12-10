from pathlib import Path

from vanta.core.models import DesktopApplication
from vanta.core.search import SearchEngine, normalize


def app(name, **kwargs):
    return DesktopApplication(
        desktop_id=f"{name.lower().replace(' ', '-')}.desktop",
        name=name,
        exec_line=kwargs.get("exec_line", name.lower()),
        desktop_file=Path("/tmp") / "app.desktop",
        generic_name=kwargs.get("generic_name", ""),
        comment=kwargs.get("comment", ""),
        keywords=kwargs.get("keywords", ()),
        categories=kwargs.get("categories", ()),
    )


def test_normalize_case_and_accents():
    assert normalize("Éléphant  CAFÉ") == "elephant cafe"


def test_exact_and_prefix_rank_above_partial():
    firefox = app("Firefox")
    firetools = app("Firetools")
    writer = app("LibreOffice Writer")
    results = SearchEngine([writer, firetools, firefox]).search("fire")
    assert [item.application.name for item in results][:2] == ["Firefox", "Firetools"]


def test_all_query_terms_must_match():
    engine = SearchEngine(
        [
            app("Visual Studio Code"),
            app("Visual Studio"),
            app("Code Editor"),
        ]
    )
    assert [r.application.name for r in engine.search("visual code")] == ["Visual Studio Code"]


def test_generic_name_and_keywords_are_searchable():
    app_item = app("Browser Z", generic_name="Web Browser", keywords=("internet", "web"))
    results = SearchEngine([app_item]).search("internet")
    assert results and results[0].application is app_item


def test_empty_query_and_limit():
    engine = SearchEngine([app("A"), app("B"), app("C")])
    assert engine.search("") == []
    assert len(engine.search("a", limit=1)) <= 1


def test_fuzzy_subsequence_is_not_arbitrary():
    engine = SearchEngine([app("Visual Studio Code"), app("Calculator")])
    results = engine.search("vsc")
    assert results
    assert results[0].application.name == "Visual Studio Code"


def test_word_initials_match_the_application_name():
    engine = SearchEngine(
        [
            app("Visual Studio Code"),
            app("Calculator"),
        ]
    )
    results = engine.search("vsc")
    assert results
    assert results[0].application.name == "Visual Studio Code"


def test_unrelated_typo_does_not_return_random_results():
    engine = SearchEngine([app("Firefox"), app("Files"), app("Terminal")])
    assert engine.search("zzqzx") == []


def test_normalize_keeps_non_latin_names_searchable():
    assert normalize("مُتصفح فايرفوكس") == "متصفح فايرفوكس"


def test_categories_are_searchable():
    item = app("Control Center", categories=("Settings", "System"))
    results = SearchEngine([item]).search("settings")
    assert results and results[0].application is item


def test_typo_tolerance_finds_a_missing_character():
    engine = SearchEngine([app("Firefox"), app("Files"), app("Terminal")])
    results = engine.search("firefx")
    assert results
    assert results[0].application.name == "Firefox"


def test_typo_tolerance_handles_adjacent_transposition():
    engine = SearchEngine([app("Firefox"), app("Files"), app("Terminal")])
    results = engine.search("fireofx")
    assert results
    assert results[0].application.name == "Firefox"
