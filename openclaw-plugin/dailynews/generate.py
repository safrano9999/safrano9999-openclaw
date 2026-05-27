#!/usr/bin/env python3
"""
Dailynews - Newspaper Generator
Konfiguration: config.json
"""

import argparse
import feedparser
import urllib.request
import re, sys, os, json
from datetime import timedelta
from datetime import datetime, date
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.lib.units import cm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                HRFlowable, PageBreak, KeepTogether)
from reportlab.lib.enums import TA_CENTER

# ─── Wetter ───────────────────────────────────────────────────────────────────

WMO_CODES = {
    0: "Klar",  1: "Ueberwiegend klar",  2: "Teils bewoelkt",  3: "Bedeckt",
    45: "Nebel", 48: "Gefrierender Nebel",
    51: "Leichter Nieselregen", 53: "Nieselregen", 55: "Starker Nieselregen",
    61: "Leichter Regen", 63: "Regen", 65: "Starker Regen",
    71: "Leichter Schnee", 73: "Schnee", 75: "Starker Schnee",
    80: "Regenschauer", 81: "Regenschauer", 82: "Starke Schauer",
    85: "Schneeschauer", 86: "Starke Schneeschauer",
    95: "Gewitter", 96: "Gewitter mit Hagel", 99: "Gewitter mit Hagel",
}

WEEKDAYS_DE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def fetch_weather(weather_cfg):
    location = weather_cfg.get("location", "Salzburg")
    timezone = weather_cfg.get("timezone", "Europe/Vienna")
    try:
        loc_enc = location.replace(" ", "+")
        geo_url = (f"https://geocoding-api.open-meteo.com/v1/search"
                   f"?name={loc_enc}&count=1&language=de&format=json")
        req = urllib.request.Request(geo_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            geo = json.loads(r.read())
        result = geo.get("results", [{}])[0]
        lat, lon = result.get("latitude"), result.get("longitude")
        if not lat:
            return None

        tz_enc = timezone.replace("/", "%2F")
        wx_url = (f"https://api.open-meteo.com/v1/forecast"
                  f"?latitude={lat}&longitude={lon}"
                  f"&daily=weathercode,temperature_2m_max,temperature_2m_min,"
                  f"precipitation_sum,windspeed_10m_max"
                  f"&hourly=temperature_2m,precipitation,windspeed_10m"
                  f"&timezone={tz_enc}&forecast_days=4")
        req = urllib.request.Request(wx_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            wx = json.loads(r.read())

        daily  = wx.get("daily",  {})
        hourly = wx.get("hourly", {})
        dates  = daily.get("time", [])

        days = []
        for i, d in enumerate(dates[:4]):
            code = (daily.get("weathercode", []) + [0])[i]
            days.append({
                "date":     d,
                "weekday":  WEEKDAYS_DE[datetime.strptime(d, "%Y-%m-%d").weekday()],
                "cond":     WMO_CODES.get(code, f"Code {code}"),
                "tmax":     (daily.get("temperature_2m_max", []) + ["?"])[i],
                "tmin":     (daily.get("temperature_2m_min", []) + ["?"])[i],
                "precip":   (daily.get("precipitation_sum",  []) + ["?"])[i],
                "wind_max": (daily.get("windspeed_10m_max",  []) + ["?"])[i],
            })

        h_times  = hourly.get("time", [])
        h_temps  = hourly.get("temperature_2m", [])
        h_precip = hourly.get("precipitation",  [])
        h_wind   = hourly.get("windspeed_10m",  [])
        today_str = dates[0] if dates else ""
        today_hours = []
        for j, ht in enumerate(h_times):
            if ht.startswith(today_str):
                hr = int(ht[11:13])
                if 6 <= hr <= 21 and hr % 3 == 0:
                    today_hours.append({
                        "hour":   f"{hr:02d}:00",
                        "temp":   (h_temps  + ["?"])[j],
                        "precip": (h_precip + ["?"])[j],
                        "wind":   (h_wind   + ["?"])[j],
                    })

        print(f"     ✓ {location}: {days[0]['cond']}, {days[0]['tmin']}–{days[0]['tmax']}°C")
        return {"location": location, "days": days, "today_hours": today_hours}

    except Exception as e:
        print(f"     ⚠ Wetter [{location}]: {e}", file=sys.stderr)
        return None

# ─── Config laden ─────────────────────────────────────────────────────────────

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.json")

def load_config(config_path=CONFIG_PATH):
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)

# ─── Styles ───────────────────────────────────────────────────────────────────

def make_styles(d):
    ACCENT  = HexColor(d["accent_color"])
    INK     = HexColor(d["ink_color"])
    BODY    = HexColor(d["body_color"])
    MUTED   = HexColor(d["muted_color"])
    LINK    = HexColor(d["link_color"])
    DIVIDER = HexColor(d["divider_color"])

    return {
        "ACCENT": ACCENT, "DIVIDER": DIVIDER,

        "header": ParagraphStyle("header",
            fontName="Helvetica-Bold", fontSize=34, textColor=ACCENT,
            spaceAfter=4, alignment=TA_CENTER, leading=40),

        "subheader": ParagraphStyle("subheader",
            fontName="Helvetica", fontSize=11, textColor=MUTED,
            spaceAfter=16, alignment=TA_CENTER),

        "section": ParagraphStyle("section",
            fontName="Helvetica-Bold", fontSize=d["font_section"], textColor=white,
            spaceBefore=20, spaceAfter=10, backColor=ACCENT,
            borderPad=6, leading=18),

        "title": ParagraphStyle("title",
            fontName="Helvetica-Bold", fontSize=d["font_headline"], textColor=INK,
            spaceAfter=6, spaceBefore=14, leading=d["font_headline"]+6),

        "body": ParagraphStyle("body",
            fontName="Helvetica", fontSize=d["font_body"], textColor=BODY,
            spaceAfter=4, leading=d["font_body"]+5),

        "link": ParagraphStyle("link",
            fontName="Helvetica-Oblique", fontSize=9, textColor=LINK, spaceAfter=2),

        "date_line": ParagraphStyle("date_line",
            fontName="Helvetica", fontSize=9, textColor=MUTED, spaceAfter=14),

        "match_round": ParagraphStyle("match_round",
            fontName="Helvetica-Bold", fontSize=12, textColor=ACCENT,
            spaceAfter=6, spaceBefore=10),

        "match_item": ParagraphStyle("match_item",
            fontName="Helvetica-Bold", fontSize=12, textColor=INK,
            spaceAfter=2, spaceBefore=6, leading=15),

        "match_date": ParagraphStyle("match_date",
            fontName="Helvetica", fontSize=10, textColor=MUTED, spaceAfter=6),

        "table_row": ParagraphStyle("table_row",
            fontName="Helvetica", fontSize=11, textColor=INK,
            spaceAfter=3, leading=14),

        "table_row_bold": ParagraphStyle("table_row_bold",
            fontName="Helvetica-Bold", fontSize=11, textColor=INK,
            spaceAfter=3, leading=14),

        "trend_item": ParagraphStyle("trend_item",
            fontName="Helvetica-Bold", fontSize=d["font_trend"], textColor=INK,
            spaceAfter=6, spaceBefore=4, leftIndent=8),

        "footer": ParagraphStyle("footer",
            fontName="Helvetica", fontSize=8, textColor=MUTED, alignment=TA_CENTER),

        "weather_day": ParagraphStyle("weather_day",
            fontName="Helvetica-Bold", fontSize=13, textColor=INK,
            spaceBefore=14, spaceAfter=4),

        "weather_detail": ParagraphStyle("weather_detail",
            fontName="Helvetica", fontSize=11, textColor=BODY,
            spaceAfter=3, leading=15),

        "weather_hour": ParagraphStyle("weather_hour",
            fontName="Courier", fontSize=10, textColor=INK,
            spaceAfter=2, leading=13),
    }

# ─── RSS Crawling ─────────────────────────────────────────────────────────────

def fetch_feed(feed_cfg, max_items):
    url            = feed_cfg["url"]
    keyword_filter = feed_cfg.get("keyword_filter", [])
    items          = []
    try:
        entries = feedparser.parse(url, request_headers={"User-Agent": "Mozilla/5.0"}).entries
        for entry in entries:
            title     = entry.get("title", "").strip()
            summary   = re.sub(r"<[^>]+>", "", entry.get("summary", "")).strip()
            link      = entry.get("link", "").strip()
            published = entry.get("published", "")
            if keyword_filter:
                if not any(kw in (title + summary).lower() for kw in keyword_filter):
                    continue
            summary = summary[:220] + "…" if len(summary) > 220 else summary
            items.append({"title": title, "summary": summary,
                          "link": link, "published": published})
            if len(items) >= max_items:
                break
    except Exception as e:
        print(f"  ⚠ Feed [{feed_cfg['name']}]: {e}", file=sys.stderr)
    return items

# ─── X Trends ────────────────────────────────────────────────────────────────

def fetch_x_trends(regions_cfg, max_per_region):
    trends  = {}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
        "Accept-Language": "de-DE,de;q=0.9",
    }
    for region_name, url in regions_cfg.items():
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                html = resp.read().decode("utf-8", errors="replace")
            ols = re.findall(r'<ol[^>]*trend-card__list[^>]*>(.*?)</ol>', html, re.DOTALL)
            found = []
            if ols:
                seen = set()
                for m in re.findall(r'<a[^>]*class="?trend-link"?[^>]*>([^<]+)</a>', ols[0]):
                    m = m.strip()
                    if m and m not in seen:
                        seen.add(m)
                        found.append(m)
                    if len(found) >= max_per_region:
                        break
            trends[region_name] = found or ["(Keine Trends verfuegbar)"]
            print(f"     ✓ {region_name}: {len(found)} Trends")
        except Exception as e:
            trends[region_name] = [f"(Fehler: {str(e)[:60]})"]
            print(f"     ⚠ {region_name}: {e}", file=sys.stderr)
    return trends

# ─── Fussball ────────────────────────────────────────────────────────────────

def espn_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read())

def fmt_dt(dt_str):
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.astimezone().strftime("%a %d.%m.  %H:%M Uhr")
    except:
        return dt_str[:16]

def fetch_fixtures(slug, n_matchdays):
    today = date.today()
    end   = today.replace(month=min(today.month + 2, 12), day=28)
    url   = (f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
             f"?dates={today.strftime('%Y%m%d')}-{end.strftime('%Y%m%d')}")
    try:
        events = espn_get(url).get("events", [])
        md_map = {}
        for ev in events:
            comp   = ev.get("competitions", [{}])[0]
            status = comp.get("status", {}).get("type", {}).get("name", "")
            if status == "STATUS_FINAL":
                continue
            rnd = (ev.get("week", {}).get("text", "") or
                   next(iter(comp.get("notes", [])), {}).get("headline", "") or "Spieltag")
            md_map.setdefault(rnd, []).append(ev)
        result = []
        for rnd, evs in list(md_map.items())[:n_matchdays]:
            games = []
            for ev in evs:
                teams = ev.get("competitions", [{}])[0].get("competitors", [])
                if len(teams) >= 2:
                    home = next((t for t in teams if t.get("homeAway") == "home"), teams[0])
                    away = next((t for t in teams if t.get("homeAway") == "away"), teams[1])
                    games.append({
                        "home": home.get("team", {}).get("displayName", "?"),
                        "away": away.get("team", {}).get("displayName", "?"),
                        "date": fmt_dt(ev.get("date", "")),
                    })
            result.append({"round": rnd, "games": games})
        return result
    except Exception as e:
        print(f"     ⚠ Fixtures [{slug}]: {e}", file=sys.stderr)
        return []

def fetch_table(slug):
    url = f"https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings"
    try:
        entries = (espn_get(url).get("children", [{}])[0]
                                .get("standings", {})
                                .get("entries", []))
        table = []
        for i, e in enumerate(entries, 1):
            stats = {s["name"]: s.get("displayValue", "?") for s in e.get("stats", [])}
            table.append({
                "pos": i,
                "team":   e.get("team", {}).get("displayName", "?"),
                "pts":    stats.get("points", "?"),
                "played": stats.get("gamesPlayed", "?"),
                "wins":   stats.get("wins", "?"),
                "draws":  stats.get("ties", "?"),
                "losses": stats.get("losses", "?"),
                "gd":     stats.get("pointDifferential", "?"),
            })
        return table
    except Exception as e:
        print(f"     ⚠ Tabelle [{slug}]: {e}", file=sys.stderr)
        return []

# ─── PDF Generierung ─────────────────────────────────────────────────────────

def build_pdf(cfg, all_feeds, all_trends, all_fixtures, all_tables, weather, output_path):
    d      = cfg["design"]
    styles = make_styles(d)
    ACCENT  = styles["ACCENT"]
    DIVIDER = styles["DIVIDER"]

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = SimpleDocTemplate(output_path, pagesize=A4,
        leftMargin=d["margin_cm"]*cm, rightMargin=d["margin_cm"]*cm,
        topMargin=d["margin_cm"]*cm,  bottomMargin=d["margin_cm"]*cm,
        title="Dailynews", author="OpenClaw")

    story = []
    now   = datetime.now()
    edition_time = now.strftime("%H:%M")
    edition_date = now.strftime("%A, %d.%m.%Y")
    hour  = now.hour
    edition = "Morgen-Ausgabe" if hour < 12 else ("Mittag-Ausgabe" if hour < 18 else "Abend-Ausgabe")

    # ── Titelkopf ─────────────────────────────────────────────────────────────
    story.append(Paragraph("DAILYNEWS", styles["header"]))
    story.append(Paragraph(f"{edition_date}  ·  {edition_time} Uhr  ·  {edition}", styles["subheader"]))
    story.append(HRFlowable(width="100%", thickness=3, color=ACCENT, spaceAfter=20))

    # ── News-Feeds ────────────────────────────────────────────────────────────
    first = True
    for feed_name, items in all_feeds.items():
        if not items:
            continue
        if not first:
            story.append(PageBreak())
        first = False
        story.append(Paragraph(f"  {feed_name}  ", styles["section"]))
        for item in items:
            url = item["link"] or ""
            block = []
            block.append(Paragraph(
                f'<link href="{url}">{item["title"]}</link>' if url else item["title"],
                styles["title"]))
            if item["summary"] and item["summary"] != item["title"]:
                block.append(Paragraph(
                    f'<link href="{url}">{item["summary"]}</link>' if url else item["summary"],
                    styles["body"]))
            if url:
                short = url[:90] + "…" if len(url) > 90 else url
                block.append(Paragraph(f'<link href="{url}">{short}</link>', styles["link"]))
            if item["published"]:
                block.append(Paragraph(item["published"][:40], styles["date_line"]))
            block.append(HRFlowable(width="100%", thickness=0.5, color=DIVIDER, spaceAfter=2))
            story.append(KeepTogether(block))
        story.append(Spacer(1, 16))

    # ── Wetter ────────────────────────────────────────────────────────────────
    if weather:
        story.append(PageBreak())
        story.append(Paragraph("DAILYNEWS", styles["header"]))
        story.append(Paragraph(f"Wetter — {weather['location']}  ·  {edition_date}", styles["subheader"]))
        story.append(HRFlowable(width="100%", thickness=3, color=ACCENT, spaceAfter=20))

        today = weather["days"][0]
        story.append(Paragraph(f"  Heute — {today['weekday']}, {today['date'][8:]}.{today['date'][5:7]}.{today['date'][:4]}  ", styles["section"]))
        story.append(Paragraph(f"{today['cond']}", styles["weather_day"]))
        story.append(Paragraph(
            f"Temperatur:  min {today['tmin']}°C  /  max {today['tmax']}°C  "
            f"  |  Niederschlag: {today['precip']} mm  |  Wind max: {today['wind_max']} km/h",
            styles["weather_detail"]))

        if weather["today_hours"]:
            story.append(Spacer(1, 8))
            story.append(Paragraph("Uhrzeit    Temp     Nied.    Wind", styles["weather_hour"]))
            story.append(HRFlowable(width="60%", thickness=0.5, color=DIVIDER, spaceAfter=2))
            for h in weather["today_hours"]:
                story.append(Paragraph(
                    f"{h['hour']}     {str(h['temp'])+'°C':>7}  {str(h['precip'])+'mm':>7}  {str(h['wind'])+'km/h':>8}",
                    styles["weather_hour"]))

        story.append(Spacer(1, 20))
        story.append(Paragraph("  Vorhersage — naechste 3 Tage  ", styles["section"]))
        for day in weather["days"][1:]:
            story.append(Paragraph(
                f"{day['weekday']}, {day['date'][8:]}.{day['date'][5:7]}.    "
                f"{day['cond']:<25}  "
                f"{day['tmin']}°C – {day['tmax']}°C  |  {day['precip']} mm  |  Wind: {day['wind_max']} km/h",
                styles["weather_detail"]))
            story.append(HRFlowable(width="100%", thickness=0.4, color=DIVIDER, spaceAfter=2))

    # ── Spielplan ─────────────────────────────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph("DAILYNEWS", styles["header"]))
    story.append(Paragraph(f"Fussball — Spielplan  ·  {edition_date}", styles["subheader"]))
    story.append(HRFlowable(width="100%", thickness=3, color=ACCENT, spaceAfter=20))
    for league_name, matchdays in all_fixtures.items():
        story.append(PageBreak())
        story.append(Paragraph(f"  {league_name}  ", styles["section"]))
        if not matchdays:
            story.append(Paragraph("Keine kommenden Spiele gefunden.", styles["body"]))
        for md in matchdays:
            story.append(Paragraph(md["round"], styles["match_round"]))
            for game in md["games"]:
                story.append(KeepTogether([
                    Paragraph(f"{game['home']}  vs.  {game['away']}", styles["match_item"]),
                    Paragraph(game["date"], styles["match_date"]),
                    HRFlowable(width="100%", thickness=0.4, color=DIVIDER, spaceAfter=2),
                ]))
        story.append(Spacer(1, 16))

    # ── Tabellen ──────────────────────────────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph("DAILYNEWS", styles["header"]))
    story.append(Paragraph(f"Fussball — Tabellen  ·  {edition_date}", styles["subheader"]))
    story.append(HRFlowable(width="100%", thickness=3, color=ACCENT, spaceAfter=20))
    for league_name, table in all_tables.items():
        story.append(Paragraph(f"  {league_name}  ", styles["section"]))
        if not table:
            story.append(Paragraph("Tabelle nicht verfuegbar.", styles["body"]))
            continue
        story.append(Paragraph("#    Verein                          Sp   S   U   N    TD   Pkt",
                                styles["table_row_bold"]))
        story.append(HRFlowable(width="100%", thickness=1, color=ACCENT, spaceAfter=4))
        for row in table:
            s = styles["table_row_bold"] if row["pos"] <= 3 else styles["table_row"]
            story.append(Paragraph(
                f"{row['pos']:>2}.  {row['team']:<30}  "
                f"{row['played']:>2}  {row['wins']:>2}  {row['draws']:>2}  "
                f"{row['losses']:>2}  {row['gd']:>5}  {row['pts']:>3}", s))
        story.append(Spacer(1, 16))

    # ── X Trends ──────────────────────────────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph("DAILYNEWS", styles["header"]))
    story.append(Paragraph(f"X Trending Topics  ·  {edition_date}", styles["subheader"]))
    story.append(HRFlowable(width="100%", thickness=3, color=ACCENT, spaceAfter=20))
    for region, trend_list in all_trends.items():
        story.append(Paragraph(f"  {region}  ", styles["section"]))
        for i, trend in enumerate(trend_list, 1):
            story.append(Paragraph(f"{i}.  {trend}", styles["trend_item"]))
        story.append(Spacer(1, 14))

    # ── Footer ────────────────────────────────────────────────────────────────
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=DIVIDER))
    story.append(Paragraph(
        f"Generiert: {now.strftime('%d.%m.%Y %H:%M')}  ·  OpenClaw  ·  config.json",
        styles["footer"]))

    doc.build(story)
    print(f"  ✅ PDF: {output_path}")

# ─── Main ─────────────────────────────────────────────────────────────────────

def default_output_name(now):
    return f"Dailynews-{now.year}.{now.month}.{now.day}-{now.hour:02d}_{now.minute:02d}.pdf"

def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Generate a Dailynews PDF.")
    parser.add_argument("--config", default=CONFIG_PATH, help="Path to config.json")
    parser.add_argument("--output", help="Exact PDF output path")
    parser.add_argument("--output-dir", default=os.path.join(os.getcwd(), "DAILYNEWS"),
                        help="Output directory when --output is not set")
    parser.add_argument("--output-name", help="PDF file name when --output is not set")
    parser.add_argument("--archive", action="store_true",
                        help="Also write an archive copy next to the output directory")
    return parser.parse_args(argv)

def main(argv=None):
    args = parse_args(argv)
    cfg = load_config(args.config)
    d   = cfg["design"]

    now       = datetime.now()
    hour      = now.hour
    edition   = "morning" if hour < 12 else ("afternoon" if hour < 18 else "evening")
    date_str  = now.strftime("%Y-%m-%d")

    if args.output:
        output_pdf = os.path.abspath(args.output)
    else:
        output_name = args.output_name or default_output_name(now)
        output_pdf = os.path.abspath(os.path.join(args.output_dir, output_name))

    reports_dir  = os.path.dirname(output_pdf)
    archive_dir  = os.path.join(reports_dir, "archive")
    archive_path = os.path.normpath(os.path.join(archive_dir, f"{date_str}-{edition}.pdf"))

    print(f"\n📰 Dailynews Generator")
    print(f"   {now.strftime('%d.%m.%Y %H:%M')} — {edition.capitalize()} Edition\n")

    # Feeds
    all_feeds = {}
    for feed_cfg in cfg["feeds"]:
        name = feed_cfg["name"]
        print(f"  📡 {name}...")
        items = fetch_feed(feed_cfg, d["items_per_feed"])
        all_feeds[name] = items
        print(f"     → {len(items)} Artikel")

    # Fussball
    print("\n  ⚽ Fussball-Daten...")
    fb = cfg["football"]
    all_fixtures = {}
    for name, slug in fb["fixture_leagues"].items():
        print(f"     📅 {name}...")
        all_fixtures[name] = fetch_fixtures(slug, fb["fixtures_matchdays"])
    all_tables = {}
    for name, slug in fb["table_leagues"].items():
        print(f"     📊 {name}...")
        all_tables[name] = fetch_table(slug)

    # Wetter
    weather = None
    if "weather" in cfg:
        print("\n  🌤 Wetter...")
        weather = fetch_weather(cfg["weather"])

    # Trends
    print("\n  🔥 X Trends...")
    tr = cfg["trends"]
    all_trends = fetch_x_trends(tr["regions"], tr["max_per_region"])

    # PDFs bauen
    print("\n  📄 Erstelle PDFs...")
    os.makedirs(reports_dir, exist_ok=True)
    if args.archive:
        os.makedirs(archive_dir, exist_ok=True)

    build_pdf(cfg, all_feeds, all_trends, all_fixtures, all_tables, weather, output_pdf)
    if args.archive:
        build_pdf(cfg, all_feeds, all_trends, all_fixtures, all_tables, weather, archive_path)
        print(f"  📁 Archiv:    {archive_path}")

    print(f"\n✅ Fertig!\n")

if __name__ == "__main__":
    main()
