"""The pictures of README.md: that each one is there, can be taken again and says what it shows. And that the logo is the same everywhere. It opens no browser."""
import pathlib
import re

import pictures

HERE = pathlib.Path(__file__).parent.parent
README = (HERE / "README.md").read_text(encoding="utf-8")
SHOWN = {**{file: says for says, file in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", README)}, **dict(re.findall(r'<img src="(docs/pictures/[^"]+)"[^>]* alt="([^"]*)"', README))}


def test_the_readme_shows_each_picture_that_can_be_taken_and_no_other():
    assert set(SHOWN) == {f"docs/pictures/{name}.png" for name in pictures.SCENES}
    assert {f.stem for f in pictures.FOLDER.iterdir()} == set(pictures.SCENES)


def test_each_picture_says_what_it_shows_to_whoever_does_not_see_it():
    assert all(len(says) > 40 for says in SHOWN.values())


def test_the_readme_says_that_what_is_in_them_is_invented():
    assert "are invented" in README and "was written for the picture" in README


def test_the_logo_is_the_same_drawing_wherever_it_is():
    drawing = lambda file: re.findall(r' (?:d="M20[^"]*"|c[xy]="[^"]*"|r="[^"]*")', (HERE / file).read_text(encoding="utf-8").replace("'", '"'))
    assert len(drawing("docs/logo/logo.svg")) == 7
    assert drawing("docs/logo/logo.svg") == drawing("docs/logo/logo-on-dark.svg") == drawing("web/app/icon.svg") == drawing("web/style.css")


def test_the_readme_shows_the_logo_in_light_and_in_dark():
    assert 'src="docs/logo/logo.svg"' in README and 'srcset="docs/logo/logo-on-dark.svg"' in README
