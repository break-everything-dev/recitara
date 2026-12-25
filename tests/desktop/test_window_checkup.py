"""The page that says whether everything is in place."""

from sampled import wait_until

from recitara.contract.checkup import Condition, Finding, Part
from recitara.desktop.model import checkup as says


def finding(part: Part, condition: Condition = Condition.OK, **changes) -> Finding:
    return Finding(part=part, condition=condition, detail="it is so.", **changes)


def test_what_is_amiss_leads_to_where_it_can_be_put_right() -> None:
    engines = finding(Part.ENGINES, Condition.PROBLEM, remedy="See: recitara engines")
    (row,) = says.rows([engines])
    assert (row["detail"], row["group"], row["condition"]) == ("It is so.", "voices", "problem")
    (row,) = says.rows([finding(Part.ENGINES, remedy="Or now: recitara download NAME")])
    assert row["group"] == "internet"
    (row,) = says.rows([finding(Part.DISK)])
    assert (row["way"], row["group"]) == ("", "")


def test_only_what_has_no_place_in_the_window_is_told_as_a_command() -> None:
    (row,) = says.rows([finding(Part.LISTENING, Condition.ADVICE, remedy="Install it with: x")])
    assert row["detail"] == "It is so. Install it with: x"


def test_the_whole_is_said_in_one_sentence() -> None:
    fine = finding(Part.DISK)
    assert says.verdict([fine]) == "Everything is in place."
    unknown = finding(Part.READER, not_asked="a.example")
    assert says.verdict([fine, unknown]) == "Everything on this computer is in place."
    advice = finding(Part.READER, Condition.ADVICE)
    assert says.verdict([fine, advice]).startswith("Audiobooks can be made.")
    assert says.verdict([advice, finding(Part.FFMPEG, Condition.PROBLEM)]).startswith("Something")


def test_the_page_shows_every_part_and_asks_a_hosted_model_only_after_a_click(
    window, monkeypatch
) -> None:
    client = window.served.client
    client.update_config({"llm_provider": "openai"})
    asked: list[bool] = []
    real = type(client).checkup

    def checkup(self, *, ask: bool = False) -> list[Finding]:
        asked.append(ask)
        return real(self, ask=ask)

    monkeypatch.setattr("recitara.client.Client.checkup", checkup)
    window.show("settings", part="checkup")
    wait_until(lambda: "Space on the disk" in window.words(), "the findings")
    assert "Everything on this computer is in place." in window.words()
    assert "7 found" in window.words()
    assert asked == [False]
    window.click(window.item("Button", text="Ask api.openai.com whether it answers"))
    wait_until(lambda: not window.items("Button", text="Ask api.openai.com whether it answers"))
    assert asked == [False, True]


def test_a_page_that_is_opened_again_looks_again(window) -> None:
    window.show("settings", part="checkup")
    wait_until(lambda: "None chosen, so characters are found" in window.words(), "the advice")
    window.click(window.item("Button", text="Choose who reads"))
    assert window.hub.navigation.place.part == "reading"
    window.served.client.update_config({"llm_provider": "ollama"})
    window.show("settings", part="checkup")
    wait_until(lambda: "Ollama (on this computer) answers" in window.words(), "the change")
