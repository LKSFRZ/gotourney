"""Award ceremony: who gets which prize, and a PDF presentation with one slide per winner."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas as pdfcanvas

from .clubs import ClubList, ClubsError
from .config import Prize
from .i18n import Translator, builtin
from .logo import Logo, load_logo
from .players import field_value
from .printing import _register_fonts, star_symbol
from .rank import Rank
from .tournament import Tournament
from .wall import format_wins, ranking

AWARDS_FILE = "awards.pdf"

# 16:9 slide, 960 x 540 pt
SLIDE_W, SLIDE_H = 960.0, 540.0

BG = colors.HexColor("#10233f")
BG_LIGHT = colors.HexColor("#173057")
TEXT = colors.HexColor("#ffffff")
TEXT_SOFT = colors.HexColor("#d6e2ee")
TEXT_MUTED = colors.HexColor("#93a8bf")
ACCENT = colors.HexColor("#e9b949")
MEDAL = {1: colors.HexColor("#e9b949"), 2: colors.HexColor("#c4ccd6"), 3: colors.HexColor("#cd8b4f")}
STONE_WHITE = colors.HexColor("#f4f1ea")
STONE_BLACK = colors.HexColor("#05090f")


class AwardError(Exception):
    pass


@dataclass
class Award:
    title: str
    player: int
    place: int
    wins: float
    games: int
    gain: float
    group: str = ""          # value of the group field (best_in_group)
    prize_type: str = ""
    performance: float = 0.0  # wins minus expected wins


def ordinal(n: int) -> str:
    """English ordinal (1st, 2nd, ...); other languages: Translator.ordinal."""
    return builtin("en").ordinal(n)


def _norm(v: str) -> str:
    return v.strip().casefold()


def compute_awards(t: Tournament, tr: Translator | None = None) -> tuple[list[Award], list[str]]:
    """The prize winners in slide order, and notes about prizes nobody qualified for.

    Prizes without a title get the default title of the output language."""
    tr = tr or builtin("en")
    if t.running_games():
        raise AwardError(f"game(s) {', '.join(map(str, t.running_games()))} still running; enter the results first")
    for r, rg in t.rounds.items():
        if not rg.complete:
            raise AwardError(f"round {r} has missing results; enter them first")
    order = ranking(t)
    place_of = {pid: i for i, pid in enumerate(order, start=1)}
    final = t.final_ratings()
    awarded: set[int] = set()
    awards: list[Award] = []
    notes: list[str] = []

    def games(pid: int) -> int:
        return sum(1 for h in t.history[pid] if h.counts_as_played)

    def make(prize: Prize, pid: int, n: int, group: str = "", group_label: str = "", place: int = 0) -> Award:
        place = place or place_of[pid]
        values = {"place": place, "ordinal": tr.ordinal(place),
                  "wins": format_wins(t.wins(pid)), "games": games(pid), "group": group_label, "n": n}
        title = prize.title.format(**values) if prize.title else tr.t(f"prize_{prize.type}", **values)
        return Award(title, pid, place, t.wins(pid), games(pid),
                     final[pid] - t.start[pid], group, prize.type, t.performance(pid))

    def eligible(prize: Prize, pid: int) -> bool:
        return not (prize.exclusive and pid in awarded) and games(pid) >= prize.min_games

    for i, prize in enumerate(t.cfg.awards.prizes, start=1):
        found: list[Award] = []
        if prize.type == "place":
            # with min_games, the places are counted among the players with enough games
            ranked = [pid for pid in order if games(pid) >= prize.min_games]
            for place in prize.places:
                if place <= len(ranked) and eligible(prize, ranked[place - 1]):
                    found.append(make(prize, ranked[place - 1], len(found) + 1, place=place))
        elif prize.type == "wins":
            for pid in order:
                if t.wins(pid) >= prize.min_wins and eligible(prize, pid):
                    found.append(make(prize, pid, len(found) + 1))
        elif prize.type == "rating_gain":
            by_gain = sorted(order, key=lambda pid: (-(final[pid] - t.start[pid]), place_of[pid]))
            for pid in by_gain:
                if len(found) >= prize.count:
                    break
                if games(pid) and eligible(prize, pid):
                    found.append(make(prize, pid, len(found) + 1))
        elif prize.type == "performance":
            perf = {pid: t.performance(pid) for pid in order}
            for pid in sorted(order, key=lambda pid: (-round(perf[pid], 9), place_of[pid])):
                if len(found) >= prize.count:
                    break
                if games(pid) and eligible(prize, pid):
                    found.append(make(prize, pid, len(found) + 1))
        elif prize.type == "best_in_group":
            known = {"club", "country", "rank"} | {f.lower() for f in t.extra_fields}
            if prize.group_field.lower() not in known:
                notes.append(f"prize {i} ({prize.title}): there is no column {prize.group_field!r}; skipped")
                continue
            for group in prize.all_groups:
                members = {_norm(v) for v in group}
                label = ", ".join(group)
                n = 0
                for pid in order:
                    if n >= prize.count:
                        break
                    value = field_value(t.players[pid], prize.group_field)
                    if _norm(value) in members and games(pid) and eligible(prize, pid):
                        n += 1
                        found.append(make(prize, pid, n, value.strip(), label))
        if not found:
            notes.append(f"prize {i} ({prize.type}, title {prize.title!r}): nobody qualifies")
        for a in found:
            awarded.add(a.player)
        awards.extend(found)
    return awards, notes


# ---------------------------------------------------------------- slides

def _fit_size(text: str, font: str, size: float, width: float, minimum: float = 14) -> float:
    while size > minimum and pdfmetrics.stringWidth(text, font, size) > width:
        size -= 1
    return size


def _stone(c, x: float, y: float, r: float, black: bool) -> None:
    c.setFillColor(STONE_BLACK if black else STONE_WHITE)
    c.setStrokeColor(colors.HexColor("#2b3f5f") if black else colors.HexColor("#c9c3b6"))
    c.setLineWidth(1.2)
    c.circle(x, y, r, stroke=1, fill=1)
    # small highlight
    c.setFillColor(colors.HexColor("#3a4a63") if black else colors.white)
    c.circle(x - r * 0.35, y + r * 0.35, r * 0.18, stroke=0, fill=1)


def _background(c, large: bool = False) -> None:
    c.setFillColor(BG)
    c.rect(0, 0, SLIDE_W, SLIDE_H, stroke=0, fill=1)
    # faint board grid in the lower right corner
    c.saveState()
    c.setStrokeColor(BG_LIGHT)
    c.setLineWidth(1)
    step = 24
    x0, y0 = SLIDE_W - 8 * step, -step
    for k in range(9):
        c.line(x0 + k * step, y0, x0 + k * step, y0 + 6 * step)
    for k in range(7):
        c.line(x0, y0 + k * step, x0 + 8 * step, y0 + k * step)
    c.restoreState()
    r = 10.5 if not large else 11
    for gx, gy, black in [(3, 2, True), (4, 3, False), (5, 2, True), (6, 4, False), (7, 3, True), (5, 4, False)]:
        _stone(c, x0 + gx * step, y0 + gy * step, r, black)


def _header(c, t: Tournament, tr: Translator, regular: str) -> None:
    c.setFillColor(TEXT_MUTED)
    c.setFont(regular, 14)
    c.drawString(40, SLIDE_H - 40, t.cfg.tournament.name or t.directory.resolve().name)
    dates = tr.date_range(t.cfg.tournament.dates)
    if dates:
        c.drawRightString(SLIDE_W - 40, SLIDE_H - 40, dates)
    c.setStrokeColor(BG_LIGHT)
    c.setLineWidth(1.5)
    c.line(40, SLIDE_H - 52, SLIDE_W - 40, SLIDE_H - 52)


def _logo_panel(c, logo: Logo, x: float, top: float, max_w: float, max_h: float) -> tuple[float, float]:
    """The logo on a white panel (dark logos would vanish on the dark slide). Returns the panel's width and height."""
    pad = 8
    w, h = logo.fit(max_w - 2 * pad, max_h - 2 * pad)
    c.setFillColor(colors.white)
    c.roundRect(x, top - h - 2 * pad, w + 2 * pad, h + 2 * pad, 8, stroke=0, fill=1)
    c.drawImage(ImageReader(logo.file()), x + pad, top - h - pad, w, h, mask="auto")
    return w + 2 * pad, h + 2 * pad


def _club_lines(club: str, font: str, size: float, width: float, lines: int = 3) -> tuple[list[str], float]:
    """The club name broken into at most ``lines`` lines, with the font size that fits."""
    while True:
        split = simpleSplit(club, font, size, width)
        if size <= 9 or (len(split) <= lines and all(pdfmetrics.stringWidth(s, font, size) <= width for s in split)):
            return split[:lines], size
        size -= 1


def _club_text(c, lines: list[str], font: str, size: float, x: float, middle: float) -> None:
    c.setFillColor(TEXT_SOFT)
    c.setFont(font, size)
    y = middle + (len(lines) - 1) * size * 0.6 - size * 0.35
    for line in lines:
        c.drawString(x, y, line)
        y -= size * 1.2


def _medal(c, cx: float, cy: float, award: Award, bold: str) -> None:
    if award.prize_type == "place" and award.place in MEDAL:
        colour, label, size = MEDAL[award.place], str(award.place), 30
    else:
        colour, label, size = ACCENT, star_symbol(), 28     # ★ (or * if the font lacks it)
    c.setFillColor(colour)
    c.setStrokeColor(colors.HexColor("#ffffff"))
    c.setLineWidth(2)
    c.circle(cx, cy, 30, stroke=1, fill=1)
    c.setFillColor(BG)
    c.setFont(bold, size)
    c.drawCentredString(cx, cy - size * 0.36, label)


def _title_slide(c, t: Tournament, tr: Translator, regular: str, bold: str, logo: Logo | None = None) -> None:
    _background(c, large=True)
    info = t.cfg.tournament
    info_club = t.cfg.output.club_name
    name = info.name or t.directory.resolve().name
    size = _fit_size(name, bold, 46, SLIDE_W - 120)
    c.setFillColor(TEXT)
    c.setFont(bold, size)
    c.drawCentredString(SLIDE_W / 2, SLIDE_H / 2 + 40, name)
    c.setFillColor(ACCENT)
    c.setFont(bold, 30)
    c.drawCentredString(SLIDE_W / 2, SLIDE_H / 2 - 10, tr.t("awards_title"))
    details = "  ·  ".join(x for x in [info.place, tr.date_range(info.dates)] if x)
    if details:
        c.setFillColor(TEXT_SOFT)
        c.setFont(regular, 20)
        c.drawCentredString(SLIDE_W / 2, SLIDE_H / 2 - 55, details)
    # logo and club name side by side, centred above the tournament name
    top, height, gap = SLIDE_H - 34, 136, 24
    panel = 0.0
    if logo:
        w, h = logo.fit(300 - 16, height - 16)
        panel = w + 16
        top -= (height - h - 16) / 2
    lines, size = _club_lines(info_club, bold, 30, SLIDE_W - 160 - panel - gap) if info_club else ([], 0)
    text_w = max((pdfmetrics.stringWidth(s, bold, size) for s in lines), default=0)
    x = (SLIDE_W - panel - text_w - (gap if panel and lines else 0)) / 2
    if logo:
        _logo_panel(c, logo, x, top, 300, height)
        x += panel + gap
    if lines:
        _club_text(c, lines, bold, size, x, SLIDE_H - 34 - height / 2)


def _award_slide(c, t: Tournament, tr: Translator, a: Award, number: int, total: int,
                 regular: str, bold: str, clubs: ClubList | None = None, logo: Logo | None = None) -> None:
    _background(c)
    _header(c, t, tr, regular)
    # logo and club name in the upper left corner, left of the medal
    x, top, height = 40.0, SLIDE_H - 66, 88
    if logo:
        w, h = _logo_panel(c, logo, x, top, 200, height)
        x, height = x + w + 14, h
    if t.cfg.output.club_name:
        lines, size = _club_lines(t.cfg.output.club_name, bold, 18, SLIDE_W / 2 - 50 - x)
        _club_text(c, lines, bold, size, x, top - (height if logo else 20) / 2)
    p = t.players[a.player]
    cx = SLIDE_W / 2
    _medal(c, cx, SLIDE_H - 118, a, bold)

    c.setFillColor(ACCENT)
    size = _fit_size(a.title, bold, 36, SLIDE_W - 120)
    c.setFont(bold, size)
    c.drawCentredString(cx, SLIDE_H - 200, a.title)

    name = f"{p.first_name} {p.surname}".strip()
    c.setFillColor(TEXT)
    size = _fit_size(name, bold, 64, SLIDE_W - 100)
    c.setFont(bold, size)
    c.drawCentredString(cx, SLIDE_H / 2 - 20, name)

    rank = p.rank or (Rank.from_gor(t.start_gor[a.player]) if a.player in t.start_gor else None)
    club = clubs.name(p.country, p.club) if clubs else p.club
    info = "  ·  ".join(x for x in [str(rank or ""), club, p.country] if x)
    c.setFillColor(TEXT_SOFT)
    c.setFont(regular, _fit_size(info, regular, 22, SLIDE_W - 120))
    c.drawCentredString(cx, SLIDE_H / 2 - 62, info)

    stats = [tr.t("award_place", place=a.place),
             tr.t("award_games", wins=format_wins(a.wins), games=a.games),
             tr.t("award_tgor", tgor=f"{t.final_ratings()[a.player]:.0f}", change=f"{a.gain:+.0f}")]
    if a.prize_type == "performance":
        stats.append(tr.t("award_performance", performance=f"{a.performance:+.2f}"))
    if a.group:
        stats.insert(0, a.group)
    c.setFillColor(TEXT_MUTED)
    c.setFont(regular, 18)
    c.drawCentredString(cx, SLIDE_H / 2 - 96, "  ·  ".join(stats))

    c.setFont(regular, 10)
    c.drawString(40, 24, f"{number} / {total}")


def awards_pdf(t: Tournament, awards: list[Award], path: Path, tr: Translator | None = None) -> Path:
    tr = tr or builtin("en")
    regular, bold = _register_fonts()
    c = pdfcanvas.Canvas(str(path), pagesize=(SLIDE_W, SLIDE_H))
    name = t.cfg.tournament.name or t.directory.resolve().name
    c.setTitle(f"{name} – {tr.t('awards_title')}")
    try:
        clubs = ClubList.load(t.directory)
    except (ClubsError, OSError):
        clubs = None                    # fall back to the club codes
    logo = load_logo(t.directory)
    if t.cfg.awards.title_slide:
        _title_slide(c, t, tr, regular, bold, logo)
        c.showPage()
    for i, a in enumerate(awards, start=1):
        _award_slide(c, t, tr, a, i, len(awards), regular, bold, clubs, logo)
        c.showPage()
    if not awards and not t.cfg.awards.title_slide:
        _title_slide(c, t, tr, regular, bold, logo)
        c.showPage()
    c.save()
    return path
