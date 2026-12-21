"""Build an editable, clean, human-looking InstaCheck PowerPoint deck."""
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# Warm, calm, human editorial palette
BG = RGBColor(0xFA, 0xF9, 0xF6)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x1C, 0x19, 0x17)
MUTED = RGBColor(0x57, 0x53, 0x4E)
BORDER = RGBColor(0xE7, 0xE5, 0xE4)
GREEN = RGBColor(0x05, 0x96, 0x69)
GREEN_SOFT = RGBColor(0xEC, 0xFD, 0xF5)
AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_SOFT = RGBColor(0xFF, 0xFB, 0xEB)
RED = RGBColor(0xDC, 0x26, 0x26)
RED_SOFT = RGBColor(0xFE, 0xF2, 0xF2)
SLATE_SOFT = RGBColor(0xF5, 0xF5, 0xF4)

FONT = "Segoe UI"
OUT_PATH = Path(__file__).resolve().parent / "InstaCheck_Presentation.pptx"


def set_bg(slide, color=BG):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, x, y, w, h, fill_color=WHITE, line_color=BORDER, radius=True, line_pt=1):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius:
        try:
            s.adjustments[0] = 0.06
        except Exception:
            pass
    s.fill.solid()
    s.fill.fore_color.rgb = fill_color
    if line_color is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line_color
        s.line.width = Pt(line_pt)
    return s


def add_text(slide, x, y, w, h, text, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.2):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_bullets(slide, x, y, w, h, items, size=16, color=INK, space_after=10):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.25
        if isinstance(item, tuple):
            lead, rest = item
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = INK
            r2 = p.add_run()
            r2.text = rest
            r2.font.name = FONT
            r2.font.size = Pt(size)
            r2.font.color.rgb = MUTED
        else:
            r = p.add_run()
            r.text = "•  " + item
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.color.rgb = color
    return tb


def add_footer(slide, num, total=8):
    add_text(slide, 0.7, 6.95, 6.0, 0.35, "InstaCheck  ·  AI Lab Project", size=10, color=MUTED)
    add_text(slide, 11.4, 6.95, 1.2, 0.35, f"{num} / {total}", size=10, color=MUTED, align=PP_ALIGN.RIGHT)


def add_header(slide, kicker, title, subtitle=None):
    add_text(slide, 0.7, 0.55, 10.0, 0.35, kicker.upper(), size=11, color=GREEN, bold=True)
    add_text(slide, 0.7, 0.88, 11.8, 0.75, title, size=32, color=INK, bold=True)
    if subtitle:
        add_text(slide, 0.7, 1.58, 11.5, 0.5, subtitle, size=15, color=MUTED)


def set_notes(slide, text):
    notes = slide.notes_slide.notes_text_frame
    notes.text = text


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ---------- SLIDE 1: Title ----------
    s = prs.slides.add_slide(blank)
    set_bg(s, BG)
    badge = add_rect(s, 0.9, 1.85, 0.85, 0.85, fill_color=INK, line_color=None, radius=True)
    tf = badge.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "✓"
    r.font.name = FONT
    r.font.size = Pt(34)
    r.font.bold = True
    r.font.color.rgb = WHITE

    add_text(s, 0.9, 2.9, 10.5, 1.1, "InstaCheck", size=62, color=INK, bold=True)
    add_text(s, 0.9, 4.0, 9.2, 1.0, "Check facts, verify news, and spot scam messages —\nright as you read.", size=24, color=MUTED, line_spacing=1.3)

    chips = [
        (0.9, "Web App", GREEN_SOFT, GREEN),
        (2.45, "Chrome Extension", SLATE_SOFT, INK),
        (4.85, "Offline ML + Live Web AI", AMBER_SOFT, AMBER),
    ]
    for cx, label, bgc, fgc in chips:
        box = add_rect(s, cx, 5.45, 2.15 if "Offline" not in label else 3.05, 0.5, fill_color=bgc, line_color=None, radius=True)
        box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        pp = box.text_frame.paragraphs[0]
        pp.alignment = PP_ALIGN.CENTER
        rr = pp.add_run()
        rr.text = label
        rr.font.name = FONT
        rr.font.size = Pt(13)
        rr.font.bold = True
        rr.font.color.rgb = fgc

    add_text(s, 0.9, 6.45, 8.0, 0.4, "AI Lab Final Project  ·  Built in iterations v1 → v13", size=12, color=MUTED)
    set_notes(s, "Hi everyone! Today I'm presenting InstaCheck — a simple tool we built for our AI Lab project to help everyday people quickly check if something online is true, false, mixed, or a scam. It works both as a website and right inside Chrome while you're reading.")

    # ---------- SLIDE 2: The Problem ----------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_header(s, "The Problem", "It's getting hard to tell what's real online.", "Everyday users shouldn't have to become detectives just to read a post or a DM.")

    cards = [
        (0.7, "Rumors spread fast", "News snippets and social posts mix opinions, half-truths, and fake headlines together.", AMBER_SOFT, AMBER, "?"),
        (4.75, "Scam DMs look urgent", "Fake prize offers, OTP traps, and urgent bank texts try to rush people before they pause to check.", RED_SOFT, RED, "!"),
        (8.8, "Chatbots can guess", "Copying everything into a normal chatbot is slow — and plain AI can sound confident even with no proof.", SLATE_SOFT, INK, "×"),
    ]
    for cx, ctitle, cbody, soft, accent, icon in cards:
        add_rect(s, cx, 2.45, 3.8, 3.35, fill_color=WHITE, line_color=BORDER)
        ic = add_rect(s, cx + 0.3, 2.75, 0.65, 0.65, fill_color=soft, line_color=None)
        ic.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        pp = ic.text_frame.paragraphs[0]
        pp.alignment = PP_ALIGN.CENTER
        rr = pp.add_run()
        rr.text = icon
        rr.font.name = FONT
        rr.font.size = Pt(22)
        rr.font.bold = True
        rr.font.color.rgb = accent
        add_text(s, cx + 0.3, 3.65, 3.2, 0.55, ctitle, size=20, bold=True)
        add_text(s, cx + 0.3, 4.25, 3.2, 1.3, cbody, size=14.5, color=MUTED, line_spacing=1.35)

    add_footer(s, 2)
    set_notes(s, "Three problems stood out to us. First, rumors and half-truths spread way faster than fact-checks. Second, scams copy real brands using fake accounts and sneaky links. And third, normal chatbots slow you down with copy-pasting and can sometimes sound super confident even when they don't actually have proof.")

    # ---------- SLIDE 3: Meet InstaCheck ----------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_header(s, "The Idea", "One simple box. Instant plain-English answers.", "You don't even have to choose between 'Fact Check' and 'Scam Check' — InstaCheck figures it out for you.")

    add_rect(s, 0.7, 2.35, 11.9, 1.05, fill_color=WHITE, line_color=INK, line_pt=1.5)
    add_text(s, 1.0, 2.58, 9.2, 0.6, "Paste a claim, news link, or sketchy message…", size=17, color=MUTED, valign=MSO_ANCHOR.MIDDLE)
    btn = add_rect(s, 10.65, 2.55, 1.65, 0.65, fill_color=INK, line_color=None)
    btn.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    pp = btn.text_frame.paragraphs[0]
    pp.alignment = PP_ALIGN.CENTER
    rr = pp.add_run()
    rr.text = "Check it"
    rr.font.name = FONT
    rr.font.size = Pt(15)
    rr.font.bold = True
    rr.font.color.rgb = WHITE

    outcomes = [
        (0.7, "Looks True", "Solid sources agree — with real clickable proof links.", GREEN_SOFT, GREEN),
        (3.73, "Looks False", "Reliable sources contradict it — no sugarcoating.", RED_SOFT, RED),
        (6.76, "Mixed / Unclear", "Doesn't guess! Offers a quick 'Investigate further' button.", AMBER_SOFT, AMBER),
        (9.79, "High Scam Risk", "Flags OTP traps, prize bait, urgency tricks, and ML patterns.", RED_SOFT, RED),
    ]
    for ox, otitle, obody, bgc, accent in outcomes:
        add_rect(s, ox, 3.85, 2.8, 2.15, fill_color=bgc, line_color=None)
        add_text(s, ox + 0.25, 4.1, 2.3, 0.5, otitle, size=18, bold=True, color=accent)
        add_text(s, ox + 0.25, 4.65, 2.3, 1.15, obody, size=13.5, color=INK, line_spacing=1.35)

    add_footer(s, 3)
    set_notes(s, "Our design rule was simple: make it usable by someone who isn't technical at all. You drop literally anything into one box — a sentence, a news link, a suspicious username, or a weird message. InstaCheck figures out what kind of check to run and answers in plain English: True, False, Mixed (with an Investigate Further button), or Scam Risk.")

    # ---------- SLIDE 4: How It Works ----------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_header(s, "How It Works", "Five simple steps behind the scenes.", "Fast, grounded in real sources, and careful not to make things up.")

    steps = [
        ("1", "Read", "Takes highlighted text, a pasted claim, link, handle, or message."),
        ("2", "Route", "Auto-detects if it's a fact to verify or a scam message."),
        ("3", "Search", "Checks Wikipedia, Google Fact Check API, DuckDuckGo, and message rules."),
        ("4", "Two Judges", "Offline ML models (Scam + Fake News) + Live Web AI weigh in."),
        ("5", "Verify & Show", "Python checks every link ID (S1, S2…) so no fake URLs slip through."),
    ]
    for idx, (num, stitle, sbody) in enumerate(steps):
        sx = 0.65 + idx * 2.45
        add_rect(s, sx, 2.55, 2.2, 3.2, fill_color=WHITE, line_color=BORDER)
        nc = add_rect(s, sx + 0.25, 2.8, 0.5, 0.5, fill_color=GREEN if idx in (3, 4) else INK, line_color=None)
        nc.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        pp = nc.text_frame.paragraphs[0]
        pp.alignment = PP_ALIGN.CENTER
        rr = pp.add_run()
        rr.text = num
        rr.font.name = FONT
        rr.font.size = Pt(16)
        rr.font.bold = True
        rr.font.color.rgb = WHITE
        add_text(s, sx + 0.25, 3.55, 1.75, 0.45, stitle, size=18, bold=True)
        add_text(s, sx + 0.25, 4.08, 1.75, 1.45, sbody, size=13, color=MUTED, line_spacing=1.35)
        if idx < 4:
            add_text(s, sx + 2.2, 3.85, 0.25, 0.4, "→", size=18, color=MUTED, bold=True, align=PP_ALIGN.CENTER)

    add_text(s, 0.7, 6.08, 11.9, 0.5, "Safety note: All verdicts stay grounded strictly in retrieved sources — zero invented URLs.", size=13, color=GREEN, bold=True, align=PP_ALIGN.CENTER)
    add_footer(s, 4)
    set_notes(s, "Under the hood, everything happens in five clean steps. It reads what you gave it, decides whether it looks like a fact or a scam, pulls live proof from real sources (Wikipedia, Google Fact Check, and web search), runs two independent judges for scams, and then Python double-checks every citation ID so the AI literally can't invent a link. Also, we never actually open suspicious phishing URLs.")

    # ---------- SLIDE 5: Two Views + Chrome Extension ----------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_header(s, "User Experience", "Built for everyday readers and developers alike.", "One FastAPI backend powers three smooth ways to use InstaCheck.")

    views = [
        (0.7, "Simple View", "For everyone", [
            "One single box — zero tech jargon",
            "Big True / False / Mixed / Scam cards",
            "One-click 'Investigate further'",
            "Two-Judge check for both news & scams",
        ], GREEN_SOFT, GREEN),
        (4.75, "Tech View", "For developers & grading", [
            "Full claim-by-claim breakdown",
            "Highlighted S1 / S2 citation links",
            "Source tiers, stances & Google ratings",
            "History sidebar & latency metrics",
        ], SLATE_SOFT, INK),
        (8.8, "Chrome Extension", "While you browse", [
            "Highlight text → floating '✓ Check' pill",
            "Right-click: 'Check this (fact or scam)'",
            "Non-blocking card in corner (Shadow DOM)",
            "No network calls until you click",
        ], AMBER_SOFT, AMBER),
    ]
    for vx, vtitle, vsub, bullets, bgc, accent in views:
        add_rect(s, vx, 2.35, 3.8, 4.05, fill_color=WHITE, line_color=BORDER)
        tag = add_rect(s, vx + 0.3, 2.62, 1.95, 0.36, fill_color=bgc, line_color=None)
        tag.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        pp = tag.text_frame.paragraphs[0]
        pp.alignment = PP_ALIGN.CENTER
        rr = pp.add_run()
        rr.text = vsub
        rr.font.name = FONT
        rr.font.size = Pt(11)
        rr.font.bold = True
        rr.font.color.rgb = accent
        add_text(s, vx + 0.3, 3.12, 3.2, 0.5, vtitle, size=22, bold=True)
        add_bullets(s, vx + 0.3, 3.75, 3.2, 2.4, bullets, size=14, space_after=10)

    add_footer(s, 5)
    set_notes(s, "Instead of forcing one cluttered screen on everyone, we split the web UI into Simple View for regular people and Tech View for detailed inspection. And the Chrome extension lets you check anything right inside the article you're reading — without switching tabs or sending data until you click.")

    # ---------- SLIDE 6: What's so good about this? ----------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_header(s, "Why It Matters", "What's so good about this?", "Three things that make InstaCheck more than a simple chatbot.")

    reasons = [
        ("01", "Two offline AI models we trained", "Trained a Scam model (5,574 messages) + a Fake-News model (12,349 articles & claims). Both run offline in <5 ms alongside Live Web AI and viral-panic style checks."),
        ("02", "Hard code safety guards", "Python validates every citation ID (rejects made-up S# links) and checks domain trustworthiness across high/medium/low tiers."),
        ("03", "Honest uncertainty + real testing", "When proof is missing, InstaCheck says Unverified instead of guessing. Every revision from v1 to v13 was saved and measured."),
    ]
    for i, (num, rtitle, rbody) in enumerate(reasons):
        ry = 2.4 + i * 1.4
        add_rect(s, 0.7, ry, 11.9, 1.18, fill_color=WHITE, line_color=BORDER)
        add_text(s, 0.95, ry + 0.28, 0.75, 0.6, num, size=24, bold=True, color=GREEN)
        add_text(s, 1.75, ry + 0.16, 10.4, 0.38, rtitle, size=18, bold=True)
        add_text(s, 1.75, ry + 0.56, 10.4, 0.55, rbody, size=13.5, color=MUTED, line_spacing=1.25)

    add_footer(s, 6)
    set_notes(s, "When we tested it, we asked ourselves: wait, couldn't someone just ask Google AI directly? For simple trivia, sure. What makes InstaCheck different is that it's not a wrapper — we trained our own offline ML model on 5,574 real messages, added Python-enforced citation and phishing guards, and actually benchmarked every version honestly.")

    # ---------- SLIDE 7: Real Dataset Report Card (Chart) ----------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_header(s, "Real Benchmarks · Offline AI", "Two trained models: 99.3% on scams, 94.1% on fake news.", "Tested on unseen holdout sets (1,115 scam texts + 2,068 news articles & claims).")

    chart_data = CategoryChartData()
    chart_data.categories = ["Accuracy", "Precision", "Scams Caught (Recall)", "F1 Score"]
    chart_data.add_series("Rules Only", (88.9, 90.3, 18.8, 31.1))
    chart_data.add_series("InstaCheck Hybrid (v13)", (99.3, 98.6, 96.0, 97.3))

    chart_shape = s.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.65), Inches(2.25), Inches(7.7), Inches(4.25), chart_data
    )
    chart = chart_shape.chart
    chart.has_legend = True
    chart.legend.include_in_layout = False
    chart.series[0].format.fill.solid()
    chart.series[0].format.fill.fore_color.rgb = RGBColor(0xD6, 0xD3, 0xD1)
    chart.series[1].format.fill.solid()
    chart.series[1].format.fill.fore_color.rgb = GREEN
    val_axis = chart.value_axis
    val_axis.maximum_scale = 105
    val_axis.minimum_scale = 0
    val_axis.has_major_gridlines = True
    plot = chart.plots[0]
    plot.has_data_labels = True
    plot.data_labels.number_format = '0.0"%"'
    plot.data_labels.font.size = Pt(10)
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END

    # Right-side Confusion Matrix & Model Comparison summary card
    add_rect(s, 8.65, 2.35, 3.95, 4.05, fill_color=WHITE, line_color=BORDER)
    add_text(s, 8.95, 2.6, 3.4, 0.4, "Confusion Matrix (1,115 unseen)", size=14, bold=True)

    cells = [
        (8.95, 3.12, "964\nSafe right", GREEN_SOFT, GREEN),
        (10.68, 3.12, "2\nFalse alarms", AMBER_SOFT, AMBER),
        (8.95, 4.18, "6\nMissed scams", RED_SOFT, RED),
        (10.68, 4.18, "143\nScams caught", GREEN_SOFT, GREEN),
    ]
    for cx, cy, txt, bgc, fgc in cells:
        b = add_rect(s, cx, cy, 1.62, 0.92, fill_color=bgc, line_color=None)
        b.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        pp = b.text_frame.paragraphs[0]
        pp.alignment = PP_ALIGN.CENTER
        rr = pp.add_run()
        rr.text = txt
        rr.font.name = FONT
        rr.font.size = Pt(13)
        rr.font.bold = True
        rr.font.color.rgb = fgc

    add_text(s, 8.95, 5.26, 3.35, 1.05, "Fake-News Model (12,349 train):\n• Full articles: 94.1% acc (94.0% F1)\n• Short claims: 63.4% (needs Web AI)\n• + 5 viral-panic & share-bait flags", size=11.5, color=INK, line_spacing=1.25)

    add_footer(s, 7)
    set_notes(s, "Here are our real report cards on unseen data. On 1,115 scam texts, keyword rules caught only 18.8%, while our trained offline model caught 96% (99.3% accuracy, only 2 false alarms). On fake news (12,349 training items), our second offline model hit 94.1% on full articles — while 63.4% on short claims proves why we still pair it with Live Web Search.")

    # ---------- SLIDE 8: Honest Limits & Wrap-Up ----------
    s = prs.slides.add_slide(blank)
    set_bg(s)
    add_header(s, "Limits & Next Steps", "Being honest about what it can — and can't — do yet.")

    add_rect(s, 0.7, 2.25, 5.75, 3.25, fill_color=WHITE, line_color=BORDER)
    add_text(s, 1.0, 2.5, 5.1, 0.45, "Current limits", size=18, bold=True)
    add_bullets(s, 1.0, 3.05, 5.1, 2.3, [
        "Offline ML is trained on SMS spam — not social profile age or follower counts.",
        "Free-tier APIs can rate-limit rapid-fire bursts (falls back safely to Unverified).",
        "Two-part 'mixed' claims are still the trickiest edge case to score perfectly.",
        "Unverified never means False — it just means proof is missing.",
    ], size=13.5, space_after=9)

    add_rect(s, 6.85, 2.25, 5.75, 3.25, fill_color=GREEN_SOFT, line_color=None)
    add_text(s, 7.15, 2.5, 5.1, 0.45, "What we'd build next", size=18, bold=True, color=GREEN)
    add_bullets(s, 7.15, 3.05, 5.1, 2.3, [
        "Inline 'Page X-Ray' highlighting every sentence directly on a news page.",
        "Upgrade short-claim Judge 1 to a transformer NLI model.",
        "Support multilingual scams and claims.",
    ], size=13.5, space_after=12)

    add_text(s, 0.7, 5.88, 11.9, 0.75, "Thanks for watching!  Questions?", size=28, bold=True, color=INK, align=PP_ALIGN.CENTER)
    add_footer(s, 8)
    set_notes(s, "To be totally upfront about limitations: our offline model was trained on SMS spam, not private social-media stats; free-tier APIs can hit rate limits under bursts; and nuanced mixed claims are the hardest edge case. Next, we'd love to add inline Page X-Ray highlights, a local NLI model so facts get two judges too, and multilingual support. Thank you — happy to take questions!")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT_PATH)
    print(f"Saved PowerPoint -> {OUT_PATH}")


if __name__ == "__main__":
    build()
