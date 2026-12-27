import io
import re
import zipfile

import pytest
from PIL import Image

from gotourney import workflow
from gotourney.config import load_config
from gotourney.logo import LogoError, convert_upload, load_logo
from gotourney.settings import read_settings, save_settings
from tests.test_web import client_for, finish, page


def picture(size=(300, 200), kind="PNG", mode="RGB") -> bytes:
    out = io.BytesIO()
    Image.new(mode, size, 0 if mode == "P" else None).save(out, kind)
    return out.getvalue()


def pages(path) -> int:
    return len(re.findall(rb"/Type /Page[^s]", path.read_bytes()))


def images(path) -> int:
    return len(re.findall(rb"/Subtype /Image", path.read_bytes()))


def send(c, app, d, **data):
    """The settings form with only the required fields, as a browser sends it with a file."""
    form = dict(name="Test", rounds="1", time="60", k_factor="3", reduction="0", floor="20k", top_bar="3d",
                komi_even="6.5", komi_handicap="0.5", random_seed="1", gor_outdated_years="5",
                rank_gor_tolerance="300", version=read_settings(d)[1], csrf=app.config["CSRF"])
    return c.post("/settings", data={**form, **data}, content_type="multipart/form-data", follow_redirects=True)


@pytest.mark.parametrize("kind,mode", [("PNG", "RGBA"), ("PNG", "P"), ("PNG", "L"), ("JPEG", "RGB"), ("JPEG", "CMYK")])
def test_any_png_or_jpg_becomes_a_png_of_limited_size(kind, mode):
    with Image.open(io.BytesIO(convert_upload(picture((4000, 1000), kind, mode)))) as im:
        assert im.format == "PNG" and im.size == (1600, 400)


@pytest.mark.parametrize("data", [b"", b"no picture", picture()[:60], picture(kind="GIF")])
def test_other_files_are_refused(data):
    with pytest.raises(LogoError):
        convert_upload(data)


def test_upload_replace_and_remove_in_the_browser(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=1)
    app, c = client_for(d)
    assert c.get("/logo").status_code == 404
    html = page(send(c, app, d, club_name=" Go Club Sampletown ", logo=(io.BytesIO(picture(kind="JPEG")), "Club.JPG")))
    assert "Settings saved" in html and "Replace the logo" in html and 'value="Go Club Sampletown"' in html
    assert (d / "logo.png").is_file() and load_config(d).output.club_name == "Go Club Sampletown"
    assert c.get("/logo").mimetype == "image/png"

    before = (d / "logo.png").read_bytes()
    r = send(c, app, d, name="Changed", logo=(io.BytesIO(b"text"), "logo.png"))
    assert r.status_code == 422 and "The logo was not accepted" in page(r)
    assert (d / "logo.png").read_bytes() == before and load_config(d).tournament.name == "Test"
    send(c, app, d)                                                     # no file chosen: the logo stays
    assert (d / "logo.png").read_bytes() == before

    send(c, app, d, logo_remove="1")
    assert load_logo(d) is None and c.get("/logo").status_code == 404
    newest = max((d / "backups").glob("*_logo*.zip"))
    assert zipfile.ZipFile(newest).read("logo.png") == before           # a removed logo can be brought back


@pytest.mark.parametrize("size", [(300, 200), (2000, 100), (100, 2000)])
@pytest.mark.parametrize("club", ["", "Go Club Sampletown", "Ein sehr langer Klubname " * 6])
def test_logo_and_club_on_every_pdf_without_more_pages(make_tournament, size, club):
    d = make_tournament([(2000 - 10 * i,) for i in range(40)], rounds=1)
    workflow.pair(d, 1)
    finish(d, 1)

    def make():
        paths, error, _ = workflow.pairing_pdfs(d, 1)
        assert not error
        return paths + [workflow.make_standings(d).pdf, workflow.make_summary(d)[0], workflow.make_awards(d).path]

    plain = [pages(p) for p in make()]
    assert not any(images(p) for p in make())
    workflow.set_logo(d, convert_upload(picture(size)))
    save_settings(d, {"output": {"club_name": club}}, read_settings(d)[1])
    paths = make()
    assert all(images(p) for p in paths)
    assert [pages(p) for p in paths] == plain


def test_a_broken_logo_file_does_not_stop_the_printing(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=1)
    (d / "logo.jpg").write_bytes(b"broken")
    workflow.pair(d, 1)
    assert workflow.pairing_pdfs(d, 1)[1] == ""
    _, c = client_for(d)
    assert "logo.jpg in the tournament folder cannot be read" in page(c.get("/settings"))
