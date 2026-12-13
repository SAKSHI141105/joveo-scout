from scout.analysis.dedupe import dedupe, normalise, prefilter_ids, title_matches
from scout.domain.models import Posting


def p(pid: str, title: str, company: str = "Acme", location: str = "Bangalore") -> Posting:
    return Posting(id=pid, title=title, company=company, location=location)


def test_normalise_drops_punctuation_and_seniority() -> None:
    assert normalise("Sr. Data-Analyst (II)") == "data analyst"
    assert normalise("C++ / C# Developer") == "c++ c# developer"
    assert normalise(None) == ""


def test_duplicates_by_id_and_by_content() -> None:
    result = dedupe(
        [
            p("a:1", "Data Analyst"),
            p("a:1", "Data Analyst"),  # same id from a second page
            p("a:2", "Senior Data Analyst"),  # same ad reposted with a new id
            p("a:3", "Data Analyst", company="Other Co"),
        ]
    )
    assert [x.id for x in result.unique] == ["a:1", "a:3"]
    assert (result.duplicate_ids, result.duplicate_content) == (1, 1)


def test_all_duplicates_and_empty() -> None:
    assert len(dedupe([p("a:1", "X"), p("a:1", "X")]).unique) == 1
    assert dedupe([]).unique == []


def test_title_prefilter_needs_every_word_of_a_variant() -> None:
    variants = ["Data Analyst", "BI Analyst"]
    assert title_matches("Senior Data Analyst - SQL", variants)
    assert title_matches("Analyst, Data & Reporting", variants)
    assert title_matches("BI Analyst", variants)
    assert not title_matches("Data Engineer", variants)
    assert prefilter_ids([p("1", "Data Analyst"), p("2", "Chef")], variants) == ["1"]


def test_no_company_is_never_a_content_duplicate() -> None:
    result = dedupe([p("a:1", "Welder", company=""), p("a:2", "Welder", company="")])
    assert len(result.unique) == 2
