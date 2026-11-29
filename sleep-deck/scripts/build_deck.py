"""Build The_Science_of_Sleep_Presentation.pptx  --  theme "Dawn" (light lavender / indigo / apricot).

Persistent objects (the "cast") are re-created on every slide under the same `!!Name`, changing only
position / size / fill / text, so PowerPoint's Morph transition can pair them. Real NASA photos of the
Sun and Moon are the hero images: same file on every slide, only moved and resized.
"""
import math, os
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
OUT = os.path.join(HERE, "..", "The_Science_of_Sleep_Presentation.pptx")

# ---------- palette & type ("Dawn") ----------
BG, WHITE, LAV = "F7F5FC", "FFFFFF", "E9E5FA"
PRIMARY, DEEP, SLATE = "5A52D5", "1F1A4D", "5F5B86"
APRICOT, APRICOT_PALE, APRICOT_DEEP = "F59E6C", "FFE9DA", "B8500F"
MOONY = "F6D365"
HEAD, BODY = "Cambria", "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def rgb(h):
    return RGBColor.from_string(h)


def E(x):  # inches -> EMU int
    return int(Inches(x))


# ---------- low-level helpers ----------
def place(shape, cx, cy, w, h, rot=0):
    shape.left, shape.top = Inches(cx - w / 2), Inches(cy - h / 2)
    shape.width, shape.height = Inches(w), Inches(h)
    shape.rotation = rot


def shadow(shape, on=True):
    spPr = shape._element.spPr
    for old in spPr.findall(qn("a:effectLst")):
        spPr.remove(old)
    eff = etree.SubElement(spPr, qn("a:effectLst"))
    if on:
        sh = etree.SubElement(eff, qn("a:outerShdw"), blurRad="228600", dist="50800", dir="5400000", algn="t", rotWithShape="0")
        c = etree.SubElement(sh, qn("a:srgbClr"), val=PRIMARY)
        etree.SubElement(c, qn("a:alpha"), val="16000")


def fill(shape, color, alpha=None):
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()
    if alpha is not None:
        clr = shape._element.spPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
        etree.SubElement(clr, qn("a:alpha"), val=str(int(alpha * 1000)))


def R(text, size=20, color=DEEP, font=BODY, italic=False, bold=False):
    return dict(text=text, size=size, color=color, font=font, italic=italic, bold=bold)


def write(tf, paras, anchor=MSO_ANCHOR.MIDDLE, margins=(0.2, 0.1, 0.2, 0.1), align=PP_ALIGN.LEFT):
    tf.word_wrap = True
    tf.auto_size = None
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (Inches(m) for m in margins)
    tf.vertical_anchor = anchor
    first = True
    for p in paras:
        runs, after = (p["runs"], p.get("after", 0)) if isinstance(p, dict) else (p, 0)
        para = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        para.alignment = align
        para.space_after = Pt(after)
        for r in runs:
            run = para.add_run()
            run.text = r["text"]
            f = run.font
            f.size, f.name, f.bold, f.italic = Pt(r["size"]), r["font"], r["bold"], r["italic"]
            f.color.rgb = rgb(r["color"])


def rounded(slide, name, cx, cy, w, h, color, shadow_on=True, radius=0.2):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, 0, 0, 1, 1)
    s.name = name
    place(s, cx, cy, w, h)
    s.adjustments[0] = min(0.5, radius / min(w, h))
    fill(s, color)
    shadow(s, shadow_on)
    return s


def oval(slide, name, cx, cy, d, color, alpha=None):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, 0, 0, 1, 1)
    s.name = name
    place(s, cx, cy, d, d)
    fill(s, color, alpha)
    shadow(s, False)
    return s


def photo(slide, name, file, cx, cy, d, alt):
    """Square real photo cropped to a circle. Same file/crop on every slide; only move + scale."""
    p = slide.shapes.add_picture(os.path.join(ASSETS, file), 0, 0, Inches(d), Inches(d))
    p.name = name
    place(p, cx, cy, d, d)
    p.auto_shape_type = MSO_SHAPE.OVAL
    p._element.nvPicPr.cNvPr.set("descr", alt)
    return p


def textbox(slide, name, cx, cy, w, h, paras, anchor=MSO_ANCHOR.TOP, margins=(0, 0, 0, 0), align=PP_ALIGN.LEFT):
    t = slide.shapes.add_textbox(0, 0, 1, 1)
    t.name = name
    place(t, cx, cy, w, h)
    write(t.text_frame, paras, anchor, margins, align)
    return t


def polyline(slide, name, pts, color, width=3.5):
    """Open freeform path through (x, y) inch points."""
    fb = slide.shapes.build_freeform(E(pts[0][0]), E(pts[0][1]))
    fb.add_line_segments([(E(x), E(y)) for x, y in pts[1:]], close=False)
    s = fb.convert_to_shape()
    s.name = name
    s.fill.background()
    s.line.color.rgb = rgb(color)
    s.line.width = Pt(width)
    shadow(s, False)
    return s


def hline(slide, name, x1, x2, y, color, width=1.0):
    return polyline(slide, name, [(x1, y), (x2, y)], color, width)


def glyph(slide, name, kind, cx, cy, d, circle_fill, glyph_fill, bang=False, outline=False):
    c = oval(slide, name + "_bg", cx, cy, d, circle_fill)
    g = slide.shapes.add_shape(kind, 0, 0, 1, 1)
    g.name = name
    place(g, cx, cy + (0.02 if bang else 0), d * 0.52, d * 0.52)
    if outline:
        g.fill.solid(); g.fill.fore_color.rgb = rgb(WHITE)
        g.line.color.rgb = rgb(glyph_fill); g.line.width = Pt(2)
    else:
        fill(g, glyph_fill)
    shadow(g, False)
    if bang:
        write(g.text_frame, [[R("!", 14, WHITE, HEAD, bold=True)]], MSO_ANCHOR.MIDDLE, (0, 0, 0, 0), PP_ALIGN.CENTER)


# ---------- cast state tables ----------
# hero photos: (cx, cy, diameter)
MOON = {1: (10.3, 3.6, 5.6), 2: (12.1, 1.45, 1.7), 3: (12.0, 2.35, 0.75), 4: (12.2, 2.3, 0.7), 5: (12.3, 1.1, 1.0),
        6: (12.3, 1.0, 0.9), 7: (12.4, 1.0, 1.1), 8: (12.4, 0.9, 0.8)}
SUN = {1: (7.2, 6.75, 1.0), 2: (1.3, 6.5, 1.0), 3: (6.75, 2.35, 0.75), 4: (6.75, -1.2, 0.75), 5: (6.75, -1.2, 0.75),
       6: (6.75, -1.2, 0.75), 7: (10.9, 4.5, 4.6), 8: (12.3, 6.45, 0.8)}
# soft background orbs: (cx, cy, diameter)
ORB1 = {1: (1.0, 6.8, 7.5), 2: (0.5, 6.5, 6.5), 3: (12.8, 6.9, 5.5), 4: (0.2, 7.2, 4.5), 5: (6.6, 7.8, 9.0),
        6: (0.4, 7.4, 5.0), 7: (11.8, 7.2, 6.5), 8: (1.0, 7.4, 5.0)}
ORB2 = {1: (6.8, 0.2, 3.2), 2: (7.5, 7.3, 4.0), 3: (0.3, 0.2, 3.0), 4: (13.0, 7.0, 3.5), 5: (13.0, 0.2, 3.4),
        6: (13.1, 0.3, 3.2), 7: (0.3, 7.2, 3.4), 8: (13.0, 0.3, 2.6)}
TRACK_ACTIVE = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 6}

# card layouts per slide: (cx, cy, w, h)
S2_POS = [(8.0, 3.05, 6.0, 1.15), (8.0, 4.35, 6.0, 1.15), (8.0, 5.65, 6.0, 1.15)]
S3_POS = [(2.85, 2.85, 4.5, 2.1), (2.85, 5.15, 4.5, 2.1)]
S4_POS = [(2.85, 2.525, 4.5, 1.45), (2.85, 4.095, 4.5, 1.45), (2.85, 5.665, 4.5, 1.45)]
S5_POS = [(3.55, 2.85, 5.9, 2.0), (9.78, 2.85, 5.9, 2.0), (3.55, 5.13, 5.9, 2.0), (9.78, 5.13, 5.9, 2.0)]
S6_POS = [(9.82, 2.3 + i * 1.12, 5.85, 1.0) for i in range(4)]
S7_POS = [(4.6, 2.4, 8.0, 1.2), (4.6, 3.8, 8.0, 1.2), (4.6, 5.2, 8.0, 1.2)]
PARK_Y = 8.7  # parked below the slide

CARD_TEXT = {
    2: [("Repair", "Our bodies repair tissues"), ("Process", "Our brains process information"), ("Restore", "Energy returns for the next day")],
    3: [("Body clock", "Circadian rhythm: daylight keeps us alert, darkness releases melatonin"),
        ("Sleep pressure", "The longer we are awake, the more adenosine builds up. Sleep lowers it.")],
    4: [("Non-REM sleep", "Light, then deep sleep: recovery, repair, slower heart rate"),
        ("REM sleep", "Active like waking; vivid dreams; memory, emotions"),
        ("Several cycles", "We repeat these stages through the night")],
    5: [("Learning and memory", "Sleep organises and strengthens what we learn", "Diekelmann & Born, 2010"),
        ("Immune system", "Helps the body respond to infections", "Besedovsky et al., 2019"),
        ("Emotions", "Less sleep: irritable, stressed, impatient", "NHLBI, 2022"),
        ("Alertness and safety", "Slower reactions and decisions: risky when driving", "")],
    6: [("Regular times", "Go to bed and wake up at similar times"), ("Screens off", "Cut phone and screen use before bed"),
        ("Calm, dark room", "Quiet, dark, comfortable; wind down before bed"),
        ("Caffeine early", "Avoid too much late in the day")],
    7: ["Sleep is not a waste of time", "Brain learns, body recovers, emotions stay balanced", "Protect your sleep tonight"],
}


def card_state(n, i):
    """State of Card{i+1} on slide n -> dict(pos=(cx,cy,w,h), fill, shadow, kind)."""
    if n == 1:
        cx, cy, w, h = S2_POS[min(i, 2)]
        return dict(pos=(cx, cy + 6, w, h), fill=WHITE, shadow=False, kind="park")
    if n == 2:
        if i < 3:
            return dict(pos=S2_POS[i], fill=WHITE, shadow=True, kind="s2")
        return dict(pos=(8.0, PARK_Y, 6.0, 1.15), fill=WHITE, shadow=False, kind="park")
    if n == 3:
        if i < 2:
            return dict(pos=S3_POS[i], fill=WHITE, shadow=True, kind="s3")
        return dict(pos=(2.85, PARK_Y, 4.5, 2.1), fill=WHITE, shadow=False, kind="park")
    if n == 4:
        if i < 3:
            return dict(pos=S4_POS[i], fill=[LAV, APRICOT_PALE, WHITE][i], shadow=True, kind="s4")
        return dict(pos=(2.85, PARK_Y, 4.5, 1.45), fill=WHITE, shadow=False, kind="park")
    if n == 5:
        return dict(pos=S5_POS[i], fill=WHITE, shadow=True, kind="s5")
    if n == 6:
        return dict(pos=S6_POS[i], fill=WHITE, shadow=True, kind="s6")
    if n == 7:
        if i < 3:
            return dict(pos=S7_POS[i], fill=[LAV, LAV, APRICOT_PALE][i], shadow=True, kind="s7")
        return dict(pos=(4.6, PARK_Y, 8.0, 1.2), fill=WHITE, shadow=False, kind="park")
    return dict(pos=(4.6, PARK_Y, 8.0, 1.2), fill=WHITE, shadow=False, kind="park")


def fill_card(shape, st, i):
    k = st["kind"]
    if k == "s2":
        h, b = CARD_TEXT[2][i]
        write(shape.text_frame, [[R(h + "   ", 24, PRIMARY, HEAD, bold=True), R(b, 22, DEEP)]], MSO_ANCHOR.MIDDLE, (0.35, 0.08, 0.25, 0.08))
    elif k == "s3":
        h, b = CARD_TEXT[3][i]
        write(shape.text_frame, [dict(runs=[R(h, 26, PRIMARY if i == 0 else APRICOT_DEEP, HEAD, bold=True)], after=4), [R(b, 20, DEEP)]], MSO_ANCHOR.MIDDLE, (0.3, 0.1, 0.25, 0.1))
    elif k == "s4":
        h, b = CARD_TEXT[4][i]
        c = [PRIMARY, APRICOT_DEEP, PRIMARY][i]
        write(shape.text_frame, [dict(runs=[R(h, 22, c, HEAD, bold=True)], after=2), [R(b, 20, DEEP)]], MSO_ANCHOR.MIDDLE, (0.3, 0.06, 0.22, 0.06))
    elif k == "s5":
        h, b, src = CARD_TEXT[5][i]
        paras = [dict(runs=[R(h, 26, PRIMARY, HEAD, bold=True)], after=2), dict(runs=[R(b, 20, DEEP)], after=2)]
        if src:
            paras.append([R(src, 12, SLATE)])
        write(shape.text_frame, paras, MSO_ANCHOR.MIDDLE, (1.35, 0.1, 0.25, 0.1))
    elif k == "s6":
        h, b = CARD_TEXT[6][i]
        write(shape.text_frame, [dict(runs=[R(h, 20, PRIMARY, HEAD, bold=True)], after=0), [R(b, 16, DEEP)]], MSO_ANCHOR.MIDDLE, (1.0, 0.04, 0.2, 0.04))
    elif k == "s7":
        write(shape.text_frame, [[R(str(i + 1) + "\t", 30, PRIMARY if i < 2 else APRICOT_DEEP, HEAD, bold=True), R(CARD_TEXT[7][i], 22, DEEP, HEAD)]], MSO_ANCHOR.MIDDLE, (0.4, 0.08, 0.3, 0.08))
        pPr = shape.text_frame.paragraphs[0]._p.get_or_add_pPr()
        pPr.set("marL", str(Inches(0.7))); pPr.set("indent", str(-Inches(0.7)))
    else:
        write(shape.text_frame, [[R(" ", 20, DEEP)]], MSO_ANCHOR.MIDDLE)


# ---------- the speech, split across slides (notes = rehearsal script) ----------
NOTES = {
 1: "[~0:15]  Good morning everyone.\n\nToday, I would like to talk about something we all do every day, but may not think much about: sleep.\n\nCUE: Hook. Something we all do every day.",
 2: "[~1:15]  We spend about one-third of our lives sleeping. But why do we need sleep? Is it simply a way for our bodies to rest, or is our brain doing important work while we sleep? Scientists have discovered that sleep is essential for our physical health, mental wellbeing, learning and memory.\n\nWHAT IS SLEEP?\nSleep is a natural state in which our bodies rest and our awareness of the outside world decreases. However, sleep is not the same as switching off a machine. While we sleep, our brain remains active and carries out several important processes. Our bodies repair tissues, our brains process information, and our energy is restored for the next day.\n\nCUE: One-third of life. Rest or brain work? Repair, process, restore.",
 3: "[~1:30]  HOW DOES OUR BODY KNOW WHEN TO SLEEP?\nOur sleep is mainly controlled by two systems. The first is our internal body clock, also called the circadian rhythm. It helps regulate when we feel awake and when we feel sleepy, and it is influenced by light and darkness. For example, daylight helps our brain stay alert, while darkness encourages the release of a hormone called melatonin, which helps prepare us for sleep.\n\nThe second system is sleep pressure. The longer we stay awake, the more our need for sleep builds up. A chemical called adenosine contributes to this feeling. As we sleep, adenosine levels decrease, helping us feel more refreshed when we wake up.\n\n(Point at the graph: the rising line is sleep pressure, the wave is the body clock. Schematic, after the two-process model.)\n\nCUE: Two systems. Body clock: light, dark, melatonin. Sleep pressure: adenosine up, then down.",
 4: "[~1:15]  WHAT HAPPENS IN THE BRAIN DURING SLEEP?\nSleep occurs in several stages, which are broadly grouped into non-REM sleep and REM sleep. Non-REM sleep includes lighter sleep and deeper sleep. During deeper sleep, our bodies focus on recovery and repair. Heart rate and breathing generally slow down, and the body carries out processes that support health.\n\nREM stands for Rapid Eye Movement sleep. During this stage, our brain activity becomes more similar to that of wakefulness, and many vivid dreams occur. REM sleep is believed to play an important role in learning, memory and emotional processing. We cycle through these stages several times during a typical night.\n\n(Point at the graph: a schematic night. Deep sleep early, REM longer later.)\n\nCUE: Non-REM: light, deep, repair. REM: dreams, memory. Several cycles.",
 5: "[~1:45]  WHY IS SLEEP IMPORTANT?\nFirst, sleep supports learning and memory. When we learn something new, such as a lesson or a skill, sleep helps the brain organise and strengthen information. This is one reason why staying up all night before an exam may not be the best idea.\n\nSecond, sleep helps our immune system. Good sleep supports the body's ability to respond to infections and maintain its normal functions. Poor sleep over time can affect our health.\n\nThird, sleep affects our emotions. When we do not get enough sleep, we may feel irritated, stressed or impatient. Even small problems can seem more difficult. Getting enough sleep can help us manage our emotions and concentrate better.\n\nFinally, sleep helps us stay alert and safe. Sleep deprivation can slow our reaction time and affect decision-making. This can be especially dangerous when driving or operating machinery.\n\nCUE: Memory. Immunity. Emotions. Alertness and safety.",
 6: "[~1:15]  HOW MUCH SLEEP DO WE NEED?\nSleep needs vary depending on age. Most adults generally need around seven to nine hours of sleep each night. Teenagers usually need around eight to ten hours. Children need even more. However, sleep quality matters as well as sleep quantity. Sleeping for enough hours but waking up repeatedly may not leave us feeling refreshed.\n\nHOW CAN WE IMPROVE OUR SLEEP?\nThere are several simple habits that can help us sleep better. Try to go to bed and wake up at similar times each day. Reduce the use of phones and other screens before bedtime. Keep your bedroom comfortable, quiet and dark. Avoid drinking too much caffeine late in the day, and try to relax before bed by reading, listening to calm music or doing gentle breathing exercises. These small changes can help establish a healthier sleep routine.\n\nCUE: Hours by age. Quality matters. Four habits: regular times, screens off, calm dark room, caffeine early.",
 7: "[~0:40]  CONCLUSION\nIn conclusion, sleep is not a waste of time. It is an essential biological process that helps our brain learn, our body recover, our emotions stay balanced and our health improve. Although we cannot see all the work that happens while we sleep, it is incredibly important.\n\nSo, the next time you feel tempted to sacrifice your sleep, remember that a good night's sleep is one of the simplest ways to support your health and help your brain perform at its best.\n\nThank you for listening.\n\nCUE: Not a waste of time. Brain, body, emotions. Protect tonight's sleep.",
 8: "[~0:05]  Leave this slide up for questions.\n\nSOURCES NOTE: peer-reviewed = Borbely et al. (2016), Diekelmann & Born (2010), Besedovsky et al. (2019), Hirshkowitz et al. (2015). Also NHLBI (2022) and NHS (n.d.).\nThe sleep graphs on slides 3 and 4 are simplified schematics drawn for this talk, not data.\n\nCUE: Thank you. Questions.",
}

TITLES = {1: "The Science of Sleep", 2: "Why do we sleep?", 3: "When do we sleep?", 4: "Inside a night of sleep",
          5: "Why sleep matters", 6: "How much, and how to improve", 7: "Conclusion", 8: "References"}

REFS = [
    [("Besedovsky, L., Lange, T., & Haack, M. (2019). The sleep-immune crosstalk in health and disease. ", 0), ("Physiological Reviews, 99", 1),
     ("(3), 1325–1380. https://doi.org/10.1152/physrev.00010.2018", 0)],
    [("Borbély, A. A., Daan, S., Wirz-Justice, A., & Deboer, T. (2016). The two-process model of sleep regulation: A reappraisal. ", 0),
     ("Journal of Sleep Research, 25", 1), ("(2), 131–143. https://doi.org/10.1111/jsr.12371", 0)],
    [("Diekelmann, S., & Born, J. (2010). The memory function of sleep. ", 0), ("Nature Reviews Neuroscience, 11", 1),
     ("(2), 114–126. https://doi.org/10.1038/nrn2762", 0)],
    [("Hirshkowitz, M., Whiton, K., Albert, S. M., Alessi, C., Bruni, O., DonCarlos, L., Hazen, N., Herman, J., Katz, E. S., Kheirandish-Gozal, L., Neubauer, D. N., O’Donnell, A. E., Ohayon, M., Peever, J., Rawding, R., Sachdeva, R. C., Setters, B., Vitiello, M. V., Ware, J. C., & Adams Hillard, P. J. (2015). National Sleep Foundation’s sleep time duration recommendations: Methodology and results summary. ", 0),
     ("Sleep Health, 1", 1), ("(1), 40–43. https://doi.org/10.1016/j.sleh.2014.12.010", 0)],
    [("National Heart, Lung, and Blood Institute. (2022, March 24). ", 0), ("Sleep deprivation and deficiency", 1),
     (". National Institutes of Health. https://www.nhlbi.nih.gov/health/sleep-deprivation", 0)],
    [("NHS. (n.d.). ", 0), ("Fall asleep faster and sleep better", 1),
     (". Every Mind Matters. https://www.nhs.uk/every-mind-matters/mental-wellbeing-tips/how-to-fall-asleep-faster-and-sleep-better/", 0)],
]

# ---------- Morph transition ----------
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
P159 = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"
MORPH_XML = f"""
<mc:AlternateContent xmlns:mc="{MC}" xmlns:p="{P}">
  <mc:Choice xmlns:p159="{P159}" xmlns:p14="{P14}" Requires="p159">
    <p:transition spd="slow" p14:dur="1200"><p159:morph option="byObject"/></p:transition>
  </mc:Choice>
  <mc:Fallback>
    <p:transition spd="slow"><p:fade/></p:transition>
  </mc:Fallback>
</mc:AlternateContent>
"""


def add_morph(slide):
    sld = slide._element
    node = etree.fromstring(MORPH_XML)
    anchor = sld.find(f"{{{P}}}clrMapOvr")
    if anchor is None:
        anchor = sld.find(f"{{{P}}}cSld")
    anchor.addnext(node)


# ---------- schematic diagrams (native shapes) ----------
def two_process_diagram(s):
    """Slide 3: schematic 24 h graph of sleep pressure (adenosine) vs body-clock alertness."""
    rounded(s, "s3_panel", 9.075, 4.05, 7.35, 4.5, WHITE)
    x0, x1, ytop, ybot = 6.0, 12.4, 3.0, 5.2
    hx = lambda h: x0 + (h - 6) / 24 * (x1 - x0)
    ly = lambda v: ybot - v * (ybot - ytop)
    rounded(s, "s3_night_band", (hx(23) + hx(30)) / 2, (ytop + ybot) / 2 - 0.05, hx(30) - hx(23), ybot - ytop + 0.2, LAV, False, 0.12)
    hline(s, "s3_axis", x0, x1, ybot + 0.1, SLATE, 1.25)
    textbox(s, "s3_caption", 9.2, 2.35, 2.6, 0.4, [[R("A 24-hour day (schematic)", 16, SLATE, italic=True)]], MSO_ANCHOR.MIDDLE)
    for h, lab in ((8.5, "Morning"), (13, "Midday"), (19, "Evening"), (26.5, "Night")):
        textbox(s, "s3_tick_" + lab, hx(h), 5.55, 1.3, 0.3, [[R(lab, 14, SLATE)]], MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
    # body-clock alertness (peaks late afternoon, lowest in the small hours)
    alert = [(hx(h), ly(0.5 + 0.36 * math.cos(2 * math.pi * (h - 17) / 24))) for h in [6 + k * 0.25 for k in range(0, 97)]]
    polyline(s, "s3_curve_clock", alert, APRICOT, 4)

    def pressure(h):
        if h < 7:
            return 0.19 - 0.04 * (h - 6)
        if h <= 23:
            return 0.15 + 0.70 * (1 - math.exp(-(h - 7) / 9)) / (1 - math.exp(-16 / 9))
        return 0.15 + 0.70 * math.exp(-(h - 23) / 2.6)
    press = [(hx(h), ly(pressure(h))) for h in [6 + k * 0.25 for k in range(0, 97)]]
    polyline(s, "s3_curve_pressure", press, PRIMARY, 4)
    # legend (one row)
    hline(s, "s3_leg_line0", 6.1, 6.7, 6.0, PRIMARY, 4)
    textbox(s, "s3_leg_text0", 8.1, 6.0, 2.5, 0.32, [[R("Sleep pressure (adenosine)", 16, DEEP)]], MSO_ANCHOR.MIDDLE)
    hline(s, "s3_leg_line1", 9.45, 10.05, 6.0, APRICOT, 4)
    textbox(s, "s3_leg_text1", 11.45, 6.0, 2.5, 0.32, [[R("Body-clock alertness", 16, DEEP)]], MSO_ANCHOR.MIDDLE)


def hypnogram(s):
    """Slide 4: schematic sleep stages across one night."""
    rounded(s, "s4_panel", 9.075, 4.05, 7.35, 4.5, WHITE)
    textbox(s, "s4_caption", 8.3, 2.3, 4.2, 0.4, [[R("One night, in stages (schematic)", 16, SLATE, italic=True)]], MSO_ANCHOR.MIDDLE)
    x0, x1 = 6.9, 12.4
    tx = lambda t: x0 + t / 8 * (x1 - x0)
    levels = {"A": 3.2, "R": 3.95, "L": 4.7, "D": 5.45}
    names = {"A": "Awake", "R": "REM", "L": "Light", "D": "Deep"}
    for k, y in levels.items():
        hline(s, "s4_grid_" + k, x0 - 0.1, x1, y, LAV, 1.5)
        textbox(s, "s4_lab_" + k, 6.2, y, 1.0, 0.3, [[R(names[k], 14, APRICOT_DEEP if k == "R" else SLATE, bold=(k == "R"))]], MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT)
    seq = [(0, "A"), (0.15, "L"), (0.4, "D"), (1.0, "L"), (1.3, "R"), (1.45, "L"), (1.8, "D"), (2.4, "L"), (2.8, "R"), (3.1, "L"),
           (3.3, "D"), (3.8, "L"), (4.2, "R"), (4.7, "L"), (4.9, "D"), (5.1, "L"), (5.6, "R"), (6.2, "L"), (6.5, "L"), (7.0, "R"),
           (7.7, "L"), (7.9, "A"), (8.0, "A")]
    pts = []
    for (t, lv), nxt in zip(seq, seq[1:] + [None]):
        pts.append((tx(t), levels[lv]))
        if nxt:
            pts.append((tx(nxt[0]), levels[lv]))
    polyline(s, "s4_hypnogram", pts, PRIMARY, 3.5)
    for j, ((t, lv), nxt) in enumerate(zip(seq, seq[1:] + [None])):
        if lv == "R" and nxt:
            polyline(s, f"s4_rem_{j}", [(tx(t), levels["R"]), (tx(nxt[0]), levels["R"])], APRICOT, 8)
    for h in (0, 2, 4, 6, 8):
        textbox(s, f"s4_tick{h}", tx(h), 5.82, 0.6, 0.3, [[R(f"{h} h", 14, SLATE)]], MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
    textbox(s, "s4_xlabel", 9.65, 6.1, 5.0, 0.3, [[R("Hours since falling asleep", 14, SLATE)]], MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)


def age_bars(s):
    """Slide 6 (left): recommended hours of sleep by age, as range bars on a 0-12 h scale."""
    rounded(s, "s6_panel", 3.55, 4.0, 5.9, 4.4, WHITE)
    textbox(s, "s6_panel_title", 3.55, 2.2, 5.3, 0.45, [[R("Hours of sleep per night", 22, PRIMARY, HEAD, bold=True)]], MSO_ANCHOR.MIDDLE)
    x0, x1 = 2.55, 5.5
    hx = lambda h: x0 + h / 12 * (x1 - x0)
    rows = [("Children", 9, 11, APRICOT), ("Teenagers", 8, 10, PRIMARY), ("Adults", 7, 9, PRIMARY)]
    for i, (lab, lo, hi, col) in enumerate(rows):
        y = 3.05 + i * 0.85
        textbox(s, "s6_age_" + lab, 1.6, y, 1.3, 0.45, [[R(lab, 20, DEEP)]], MSO_ANCHOR.MIDDLE)
        rounded(s, "s6_track_" + lab, (x0 + x1) / 2, y, x1 - x0, 0.36, LAV, False, 0.18)
        rounded(s, "s6_bar_" + lab, (hx(lo) + hx(hi)) / 2, y, hx(hi) - hx(lo), 0.36, col, False, 0.18)
        textbox(s, "s6_range_" + lab, 6.0, y, 0.8, 0.4, [[R(f"{lo}–{hi}", 16, DEEP, bold=True)]], MSO_ANCHOR.MIDDLE)
    for h in (0, 3, 6, 9, 12):
        textbox(s, f"s6_tick{h}", hx(h), 5.45, 0.5, 0.3, [[R(str(h), 14, SLATE)]], MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
    textbox(s, "s6_quality", 3.55, 5.88, 5.3, 0.4, [[R("Quality matters as well as quantity", 18, APRICOT_DEEP, HEAD, italic=True)]], MSO_ANCHOR.MIDDLE)
    textbox(s, "s6_src_left", 3.55, 6.5, 5.9, 0.25, [[R("Hours: Hirshkowitz et al. (2015); children = school-age", 12, SLATE)]], MSO_ANCHOR.MIDDLE)


# ---------- slide builder ----------
def build(n):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(BG)

    # 1) background orbs
    o = ORB1[n]; oval(s, "!!Orb1", o[0], o[1], o[2], LAV, 70)
    o = ORB2[n]; oval(s, "!!Orb2", o[0], o[1], o[2], APRICOT_PALE, 75)

    # 2) slide-specific content (plain names; fades)
    if n == 1:
        textbox(s, "s1_tagline", 3.95, 4.75, 6.3, 0.95, [[R("Why do we need sleep, and what is the brain doing while we sleep?", 24, SLATE, italic=True)]], MSO_ANCHOR.TOP)
        textbox(s, "s1_presenter", 3.9, 6.05, 6.2, 0.8, [dict(runs=[R("Linuk Methsaga Arandara · 25MBB004", 20, DEEP)], after=2), [R("IBMBB, University of Colombo", 20, DEEP)]], MSO_ANCHOR.TOP)
    if n == 2:
        textbox(s, "s2_stat", 2.6, 2.55, 3.9, 1.7, [[R("1/3", 110, PRIMARY, HEAD, bold=True)]], MSO_ANCHOR.MIDDLE)
        textbox(s, "s2_stat_cap", 2.6, 4.1, 3.9, 0.9, [[R("of our lives is spent asleep", 26, DEEP)]], MSO_ANCHOR.TOP)
        textbox(s, "s2_question", 2.6, 5.3, 3.9, 1.1, [[R("Just rest, or active brain work?", 26, APRICOT_DEEP, HEAD, italic=True)]], MSO_ANCHOR.TOP)
        textbox(s, "s2_header", 8.0, 2.0, 6.0, 0.45, [[R("While we sleep, the brain stays active:", 22, SLATE)]], MSO_ANCHOR.MIDDLE)
    if n == 3:
        two_process_diagram(s)
    if n == 4:
        hypnogram(s)
    if n == 6:
        age_bars(s)
        textbox(s, "s6_src_right", 9.82, 6.5, 5.85, 0.25, [[R("Habits: NHS (n.d.)", 12, SLATE)]], MSO_ANCHOR.MIDDLE)
    if n == 7:
        textbox(s, "s7_quote", 4.6, 6.3, 8.0, 0.9, [[R("“A good night’s sleep is one of the simplest ways to support your health and help your brain perform at its best.”", 20, SLATE, italic=True)]], MSO_ANCHOR.MIDDLE)
    if n == 8:
        textbox(s, "s8_credit", 5.4, 6.55, 9.6, 0.3, [[R("Moon and Sun photographs: NASA (public domain), via Wikimedia Commons", 12, SLATE)]], MSO_ANCHOR.MIDDLE)

    # 2b) real hero photos sit above panels so the Sun/Moon can act as diagram icons
    m = MOON[n]; photo(s, "!!Moon", "moon_nasa.jpg", m[0], m[1], m[2], "Photograph of the full Moon (NASA)")
    u = SUN[n]; photo(s, "!!Sun", "sun_nasa_sdo.jpg", u[0], u[1], u[2], "Photograph of the Sun from NASA's Solar Dynamics Observatory")

    # 3) persistent cards
    for i in range(4):
        cs = card_state(n, i)
        cx, cy, w, h = cs["pos"]
        sh = rounded(s, f"!!Card{i + 1}", cx, cy, w, h, cs["fill"], cs["shadow"], 0.45 if cs["kind"] == "s7" else 0.2)
        fill_card(sh, cs, i)

    # 4) overlays on cards
    if n == 5:
        for i, (kind, bang, outl) in enumerate(((MSO_SHAPE.CLOUD, False, True), (MSO_SHAPE.HEART, False, False), (MSO_SHAPE.SMILEY_FACE, False, True), (MSO_SHAPE.ISOSCELES_TRIANGLE, True, False))):
            cx, cy, w, h = S5_POS[i]
            glyph(s, f"s5_glyph{i + 1}", kind, cx - w / 2 + 0.75, cy, 0.85, LAV if i % 2 == 0 else APRICOT_PALE, PRIMARY if i % 2 == 0 else APRICOT_DEEP, bang, outl)
    if n == 6:
        for i in range(4):
            cx, cy, w, h = S6_POS[i]
            c = oval(s, f"s6_num_bg{i + 1}", cx - w / 2 + 0.55, cy, 0.6, LAV if i % 2 == 0 else APRICOT_PALE)
            write(c.text_frame, [[R(str(i + 1), 20, PRIMARY if i % 2 == 0 else APRICOT_DEEP, HEAD, bold=True)]], MSO_ANCHOR.MIDDLE, (0, 0, 0, 0), PP_ALIGN.CENTER)
    if n == 8:
        tb = textbox(s, "s8_refs", 6.67, 3.85, 12.1, 4.5, [], MSO_ANCHOR.TOP)
        tf = tb.text_frame
        tf.word_wrap = True
        first = True
        for ref in REFS:
            para = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            para.space_after = Pt(8)
            pPr = para._p.get_or_add_pPr()
            pPr.set("marL", str(Inches(0.5))); pPr.set("indent", str(-Inches(0.5)))  # APA hanging indent
            for text, it in ref:
                run = para.add_run(); run.text = text
                run.font.size, run.font.name, run.font.italic = Pt(14), BODY, bool(it)
                run.font.color.rgb = rgb(DEEP)

    # 5) trackers
    act = TRACK_ACTIVE.get(n)
    for k in range(1, 7):
        cx = 6.67 + (k - 3.5) * 0.5
        cy = 6.9 if n > 1 else 8.1
        d = 0.28 if act == k else 0.16
        oval(s, f"!!Tracker{k}", cx, cy, d, PRIMARY if act == k else "D0CAF0")

    # 6) title + slide number
    if n == 1:
        textbox(s, "!!Title", 0.8 + 2.3, 1.6 + 1.25, 4.6, 2.5, [[R(TITLES[1], 58, DEEP, HEAD, bold=True)]], MSO_ANCHOR.TOP)
    else:
        textbox(s, "!!Title", 0.6 + 5.2, 0.55 + 0.5, 10.4, 1.0, [[R(TITLES[n], 40, DEEP, HEAD, bold=True)]], MSO_ANCHOR.MIDDLE)
    textbox(s, "!!SlideNum", 12.65, 7.17 if n > 1 else 8.2, 0.6, 0.3, [[R(str(n), 14, DEEP)]], MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT)

    for el in s.shapes._spTree.iter(qn("p:style")):
        pass
    for el in list(s.shapes._spTree.iter(qn("p:style"))):
        el.getparent().remove(el)
    s.notes_slide.notes_text_frame.text = NOTES[n]
    if n >= 2:
        add_morph(s)
    names = [sh.name for sh in s.shapes]
    assert len(names) == len(set(names)), f"duplicate names on slide {n}: {sorted({x for x in names if names.count(x) > 1})}"
    return s


for i in range(1, 9):
    build(i)
prs.core_properties.title = "The Science of Sleep"
prs.core_properties.author = "Linuk Methsaga Arandara"
prs.save(OUT)
print("saved", os.path.abspath(OUT))
