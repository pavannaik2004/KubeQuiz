"""Build the KubeQuiz SEE Lab report on top of the department's report format."""
import copy
import re
import sys

import docx
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

TEMPLATE, MEDIA, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
TITLE = "KubeQuiz: A Kubernetes-Based Scalable Online Quiz System"
BODY_FONT = "Times New Roman"
CODE_FONT = "Consolas"

d = docx.Document(TEMPLATE)
body = d.element.body
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# --------------------------------------------------------------------------
# 1. Cover page and certificate: fill in the title, keep everything else.
# --------------------------------------------------------------------------
children = list(body.iterchildren())
for t in body.iter(W + "t"):
    if t.text and "Title of your Laboratory" in t.text:
        t.text = TITLE
    elif t.text and "Project Title" in t.text:
        t.text = "\u2018" + TITLE + "\u2019"
        rpr = t.getparent().find(W + "rPr")
        col = rpr.find(W + "color") if rpr is not None else None
        if col is not None:
            col.set(W + "val", "000000")
        # the template breaks the line after the title; with a long title that
        # stretches the justified line, so let the sentence flow instead
        t.text += " "
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        para = t.getparent().getparent()
        for br in list(para.iter(W + "br")):
            prev = br.getprevious()
            if prev is not None and prev.tag == W + "t" and not prev.text.endswith(" "):
                prev.text += " "
                prev.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            br.getparent().remove(br)

# Drop the outline "Table of Contents" that follows the certificate; the
# chapters below follow that outline and a real TOC replaces it.
sect_idx = next(i for i, el in enumerate(children)
                if el.tag == W + "p" and el.find(".//" + W + "sectPr") is not None)
for el in children[sect_idx + 1:]:
    if el.tag != W + "sectPr":
        body.remove(el)


# --------------------------------------------------------------------------
# 2. Styles
# --------------------------------------------------------------------------
def set_fonts(rpr_owner, font, size=None, bold=None, italic=None, color=None):
    rpr = rpr_owner.get_or_add_rPr()
    for old in rpr.findall(qn("w:rFonts")):
        rpr.remove(old)
    rf = OxmlElement("w:rFonts")
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), font)
    rpr.insert(0, rf)
    return rpr


def para_style(name, font=BODY_FONT, size=12, bold=False, italic=False,
               align=None, before=0, after=6, line=1.5, keep_next=False,
               left=0, outline=None, color=None, page_break=False, based="Normal"):
    styles = d.styles
    try:
        st = styles[name]
    except KeyError:
        st = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    st.base_style = styles[based] if based else None
    f = st.font
    f.name, f.size, f.bold, f.italic = font, Pt(size), bold, italic
    if color:
        f.color.rgb = RGBColor.from_string(color)
    set_fonts(st.element, font)
    pf = st.paragraph_format
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    pf.line_spacing = line
    pf.keep_with_next = keep_next
    pf.left_indent = Inches(left) if left else None
    pf.page_break_before = page_break
    if align is not None:
        pf.alignment = align
    ppr = st.element.get_or_add_pPr()
    for old in ppr.findall(qn("w:outlineLvl")) + ppr.findall(qn("w:numPr")):
        ppr.remove(old)
    if outline is not None:
        ol = OxmlElement("w:outlineLvl")
        ol.set(qn("w:val"), str(outline))
        ppr.append(ol)
    return st


J = WD_ALIGN_PARAGRAPH.JUSTIFY
C = WD_ALIGN_PARAGRAPH.CENTER
para_style("KQ Body", align=J, after=6)
para_style("KQ Bullet", align=J, after=3)
para_style("Heading 2", size=18, bold=True, before=0, after=18, line=1.0,
           keep_next=True, outline=1, page_break=True)
para_style("Heading 3", size=14, bold=True, before=14, after=6, line=1.15,
           keep_next=True, outline=2)
h4 = para_style("heading 4", size=12, bold=True, before=10, after=4, line=1.15,
                keep_next=True, outline=3)
para_style("KQ Code", font=CODE_FONT, size=9, after=0, line=1.0, left=0.15)
para_style("KQ FigureCaption", size=11, italic=True, align=C, before=4, after=12, line=1.0)
para_style("KQ TableCaption", size=11, italic=True, align=C, before=10, after=4,
           line=1.0, keep_next=True)
para_style("KQ Cell", size=10.5, after=0, line=1.0)
para_style("KQ FrontTitle", size=16, bold=True, align=C, after=12, line=1.0)
para_style("toc 1", size=12, after=4, line=1.0)
para_style("toc 2", size=12, bold=True, before=8, after=2, line=1.0)
para_style("toc 3", size=12, after=2, line=1.0, left=0.3)
para_style("toc 4", size=11, after=1, line=1.0, left=0.6)

# Chapter headings get the template's rule under them.
h2ppr = d.styles["Heading 2"].element.get_or_add_pPr()
pbdr = OxmlElement("w:pBdr")
bottom = OxmlElement("w:bottom")
for k, v in (("w:val", "single"), ("w:sz", "8"), ("w:space", "4"), ("w:color", "000000")):
    bottom.set(qn(k), v)
pbdr.append(bottom)
h2ppr.append(pbdr)
# keep the shading for code lines
code_ppr = d.styles["KQ Code"].element.get_or_add_pPr()
shd = OxmlElement("w:shd")
for k, v in (("w:val", "clear"), ("w:color", "auto"), ("w:fill", "F2F2F2")):
    shd.set(qn(k), v)
code_ppr.append(shd)

# --------------------------------------------------------------------------
# 3. Numbering: one bullet list and restartable decimal lists
# --------------------------------------------------------------------------
numbering = d.part.numbering_part.element
abs_ids = [int(x.get(qn("w:abstractNumId"))) for x in numbering.findall(qn("w:abstractNum"))]
num_ids = [int(x.get(qn("w:numId"))) for x in numbering.findall(qn("w:num"))]
next_abs, next_num = max(abs_ids + [0]) + 1, max(num_ids + [0]) + 1


def add_abstract(fmt, text, font=None):
    global next_abs
    a = OxmlElement("w:abstractNum")
    a.set(qn("w:abstractNumId"), str(next_abs))
    mlt = OxmlElement("w:multiLevelType")
    mlt.set(qn("w:val"), "singleLevel")
    a.append(mlt)
    lvl = OxmlElement("w:lvl")
    lvl.set(qn("w:ilvl"), "0")
    for tag, val in (("w:start", "1"), ("w:numFmt", fmt), ("w:lvlText", text), ("w:lvlJc", "left")):
        e = OxmlElement(tag)
        e.set(qn("w:val"), val)
        lvl.append(e)
    ppr = OxmlElement("w:pPr")
    ind = OxmlElement("w:ind")
    ind.set(qn("w:left"), "720")
    ind.set(qn("w:hanging"), "360")
    ppr.append(ind)
    lvl.append(ppr)
    if font:
        rpr = OxmlElement("w:rPr")
        rf = OxmlElement("w:rFonts")
        for k in ("w:ascii", "w:hAnsi", "w:hint"):
            rf.set(qn(k), font if k != "w:hint" else "default")
        rpr.append(rf)
        lvl.append(rpr)
    a.append(lvl)
    first_num = numbering.find(qn("w:num"))
    if first_num is not None:
        first_num.addprevious(a)
    else:
        numbering.append(a)
    next_abs += 1
    return next_abs - 1


def add_num(abs_id, restart=False):
    global next_num
    n = OxmlElement("w:num")
    n.set(qn("w:numId"), str(next_num))
    an = OxmlElement("w:abstractNumId")
    an.set(qn("w:val"), str(abs_id))
    n.append(an)
    if restart:
        ov = OxmlElement("w:lvlOverride")
        ov.set(qn("w:ilvl"), "0")
        so = OxmlElement("w:startOverride")
        so.set(qn("w:val"), "1")
        ov.append(so)
        n.append(ov)
    numbering.append(n)
    next_num += 1
    return next_num - 1


BULLET_ABS = add_abstract("bullet", "\u2022", BODY_FONT)
DECIMAL_ABS = add_abstract("decimal", "%1.")
BULLET_NUM = add_num(BULLET_ABS)


def set_num(p, num_id):
    ppr = p._p.get_or_add_pPr()
    numpr = OxmlElement("w:numPr")
    il = OxmlElement("w:ilvl")
    il.set(qn("w:val"), "0")
    ni = OxmlElement("w:numId")
    ni.set(qn("w:val"), str(num_id))
    numpr.append(il)
    numpr.append(ni)
    ppr.insert(1 if ppr.find(qn("w:pStyle")) is not None else 0, numpr)


# --------------------------------------------------------------------------
# 4. Content helpers
# --------------------------------------------------------------------------
TOKEN = re.compile(r"(\*\*.+?\*\*|`.+?`)")


def runs(p, text, size=None):
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2])
            r.bold = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1])
            r.font.name = CODE_FONT
            set_fonts(r._r, CODE_FONT)
            r.font.size = Pt((size or 12) - 1.5)
        else:
            r = p.add_run(part)
        if size and not part.startswith("`"):
            r.font.size = Pt(size)
    return p


def P(text):
    return runs(d.add_paragraph(style="KQ Body"), text)


def chapter(title):
    d.add_paragraph(title, style="Heading 2")


def H3(title):
    d.add_paragraph(title, style="Heading 3")


def H4(title):
    d.add_paragraph(title, style="heading 4")


def bullets(items):
    for it in items:
        p = runs(d.add_paragraph(style="KQ Bullet"), it)
        set_num(p, BULLET_NUM)


def steps(items):
    nid = add_num(DECIMAL_ABS, restart=True)
    for it in items:
        p = runs(d.add_paragraph(style="KQ Bullet"), it)
        set_num(p, nid)


def code(text):
    lines = text.strip("\n").split("\n")
    for i, line in enumerate(lines):
        p = d.add_paragraph(style="KQ Code")
        r = p.add_run(line if line else " ")
        if i == 0:
            p.paragraph_format.space_before = Pt(4)
        if i == len(lines) - 1:
            p.paragraph_format.space_after = Pt(8)
        else:
            p.paragraph_format.keep_with_next = True


def figure(img, caption, width=6.2):
    p = d.add_paragraph(style="KQ Body")
    p.alignment = C
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(f"{MEDIA}/{img}", width=Inches(width))
    d.add_paragraph(caption, style="KQ FigureCaption")


def cell_borders(cell, style="single", color="808080", sz="4"):
    tcpr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        for k, v in (("w:val", style), ("w:sz", sz), ("w:space", "0"), ("w:color", color)):
            e.set(qn(k), v)
        b.append(e)
    tcpr.append(b)


def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    for k, v in (("w:val", "clear"), ("w:color", "auto"), ("w:fill", fill)):
        s.set(qn(k), v)
    tcpr.append(s)


def table(caption, header, rows, widths):
    d.add_paragraph(caption, style="KQ TableCaption")
    t = d.add_table(rows=len(rows) + 1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    total = sum(widths)
    widths = [w * 6.2 / total for w in widths]
    keep = len(rows) <= 12
    for ri, row in enumerate([header] + rows):
        tr = t.rows[ri]._tr
        trpr = tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        trpr.append(cs)
        if ri == 0:
            th = OxmlElement("w:tblHeader")
            trpr.append(th)
        for ci, val in enumerate(row):
            cell = t.cell(ri, ci)
            cell.width = Inches(widths[ci])
            cell_borders(cell)
            if ri == 0:
                shade(cell, "D9E2F3")
            p = cell.paragraphs[0]
            p.style = d.styles["KQ Cell"]
            runs(p, val if ri else f"**{val}**", size=10.5)
            if keep and ri < len(rows):
                p.paragraph_format.keep_with_next = True
    # grid widths
    grid = t._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(w * 1440)))
    tblpr = t._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, v in (("top", "40"), ("left", "90"), ("bottom", "40"), ("right", "90")):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:w"), v)
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    look = tblpr.find(qn("w:tblLook"))
    if look is not None:
        look.addprevious(mar)
    else:
        tblpr.append(mar)
    spacer = d.add_paragraph(style="KQ Body")
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = 1.0


def screenshot(what, caption):
    t = d.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = t.cell(0, 0)
    cell.width = Inches(6.0)
    cell_borders(cell, style="dashed", color="7F7F7F", sz="8")
    shade(cell, "FAFAFA")
    tr = t.rows[0]._tr
    trpr = tr.get_or_add_trPr()
    h = OxmlElement("w:trHeight")
    h.set(qn("w:val"), str(int(2.3 * 1440)))
    h.set(qn("w:hRule"), "atLeast")
    trpr.append(h)
    tcpr = cell._tc.get_or_add_tcPr()
    va = OxmlElement("w:vAlign")
    va.set(qn("w:val"), "center")
    tcpr.append(va)
    p = cell.paragraphs[0]
    p.style = d.styles["KQ Cell"]
    p.alignment = C
    p.paragraph_format.keep_with_next = True
    r = p.add_run("[ Insert screenshot ]")
    r.bold = True
    r.font.color.rgb = RGBColor(0x7F, 0x7F, 0x7F)
    p2 = cell.add_paragraph(style="KQ Cell")
    p2.alignment = C
    p2.paragraph_format.keep_with_next = True
    r2 = p2.add_run(what)
    r2.font.color.rgb = RGBColor(0x7F, 0x7F, 0x7F)
    d.add_paragraph(caption, style="KQ FigureCaption")


def field(paragraph, instr, placeholder="Right-click and choose Update Field."):
    def fc(kind):
        r = OxmlElement("w:r")
        f = OxmlElement("w:fldChar")
        f.set(qn("w:fldCharType"), kind)
        r.append(f)
        return r
    paragraph._p.append(fc("begin"))
    r = OxmlElement("w:r")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r.append(it)
    paragraph._p.append(r)
    paragraph._p.append(fc("separate"))
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = placeholder
    r.append(t)
    paragraph._p.append(r)
    paragraph._p.append(fc("end"))


def front_title(text, page_break=True):
    p = d.add_paragraph(text, style="KQ FrontTitle")
    p.paragraph_format.page_break_before = page_break
    return p


def page_label():
    p = d.add_paragraph(style="KQ Body")
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("Page No.")
    r.bold = True


def set_pgnum(section, fmt):
    sp = section._sectPr
    for old in sp.findall(qn("w:pgNumType")):
        sp.remove(old)
    pn = OxmlElement("w:pgNumType")
    pn.set(qn("w:fmt"), fmt)
    pn.set(qn("w:start"), "1")
    # schema order: pgNumType goes after pgMar/paperSrc/pgBorders/lnNumType
    anchor = sp.find(qn("w:pgMar"))
    anchor.addnext(pn)


def set_margins(section):
    sp = section._sectPr
    pm = sp.find(qn("w:pgMar"))
    for k, v in (("w:top", "1440"), ("w:bottom", "1440"), ("w:left", "1440"),
                 ("w:right", "1440"), ("w:header", "708"), ("w:footer", "567")):
        pm.set(qn(k), v)


# --------------------------------------------------------------------------
# 5. Front matter (section 2: roman page numbers)
# --------------------------------------------------------------------------
sec2 = d.sections[-1]
set_margins(sec2)
set_pgnum(sec2, "lowerRoman")
footer = sec2.footer
footer.is_linked_to_previous = False
fp = footer.paragraphs[0]
fp.alignment = C
field(fp, "PAGE", "1")
for r in fp.runs:
    r.font.name = BODY_FONT
    r.font.size = Pt(11)

front_title("Table of Contents", page_break=False)
page_label()
field(d.add_paragraph(style="KQ Body"), r'TOC \o "2-4" \h \z \u')
front_title("List of Figures")
page_label()
field(d.add_paragraph(style="KQ Body"), r'TOC \h \z \t "KQ FigureCaption,1"')
front_title("List of Tables")
page_label()
field(d.add_paragraph(style="KQ Body"), r'TOC \h \z \t "KQ TableCaption,1"')

# --------------------------------------------------------------------------
# 6. Chapters (section 3: arabic page numbers from 1)
# --------------------------------------------------------------------------
sec3 = d.add_section(WD_SECTION.NEW_PAGE)
set_pgnum(sec3, "decimal")

# ===================== 1. Introduction =====================================
chapter("1. Introduction")
H3("1.1 Background and Motivation")
P("Online examinations are now a routine part of teaching, from short weekly quizzes to "
  "internal assessments taken by a whole batch at once. Their load is very uneven. The system "
  "is nearly idle for most of the day, and then, when an examination opens, most students "
  "arrive within the same minute, open the same quiz and submit within the same time window. "
  "A single, manually configured server handles this badly. Sized for the average, it slows "
  "down or fails at the moment it matters most; sized for the peak, it wastes capacity for the "
  "rest of the day; and if it crashes, the examination stops for every student.")
P("This project, **KubeQuiz**, addresses that problem with standard DevOps tools. The quiz "
  "platform runs as several identical copies (replicas) behind one address, adds copies "
  "automatically when simulated students arrive, removes them when the load ends, and can be "
  "rebuilt from nothing on a Linux machine with a single command. Every step of that process "
  "is described in this report together with the evidence that it works: automated tests, "
  "a continuous-integration pipeline and measured load-test runs.")

H3("1.2 Overview of DevOps Culture and Practices")
P("DevOps is a set of practices that shortens the time from a code change to that change "
  "running reliably in production, by bringing development and operations together [5]. It is "
  "usually summarised by a few core practices, each of which appears in this project:")
bullets([
    "**Version control for everything.** Application code, Dockerfile, Kubernetes manifests, "
    "Ansible playbooks, dashboards and the CI pipeline all live in one Git repository.",
    "**Continuous integration.** Every push runs linting, unit tests, infrastructure validation "
    "and an end-to-end deployment test on a temporary Kubernetes cluster (Chapter 7).",
    "**Infrastructure as Code (IaC).** The environment is described in files (manifests and "
    "playbooks) rather than created by hand, so it can be rebuilt identically [11].",
    "**Automation and idempotency.** One Ansible playbook performs the whole deployment; "
    "running it a second time changes nothing.",
    "**Monitoring and feedback.** Prometheus and Grafana show the system's behaviour while it "
    "runs, and measured data was used twice to change the design.",
])
P("The work itself followed an iterative process of seven phases (Figure 1.1). Each phase was "
  "verified before the next one started, and measurements from the final phase were fed back "
  "into earlier phases, which is the feedback loop that DevOps practice recommends.")
figure("image2.png", "Figure 1.1: The seven-phase process followed in the project")

H3("1.3 Problem Statement")
P("The problem assigned for this laboratory is reproduced in Table 1.1. Every chapter of this "
  "report traces back to one of its lines.")
table("Table 1.1: The assigned problem", ["Item", "Requirement"], [
    ["Title", "Kubernetes-Based Online Quiz System"],
    ["Concept", "A scalable online examination platform"],
    ["Docker", "Quiz application containers"],
    ["Kubernetes", "Multiple application replicas"],
    ["Ansible", "Automated deployment"],
    ["Extension", "Horizontal scaling based on simulated users"],
], [1.3, 4.9])
P("Stated as one problem: build an online quiz platform that runs as several interchangeable "
  "containers on Kubernetes, is deployed end to end by Ansible, and grows and shrinks its number "
  "of replicas automatically in response to the number of active (simulated) students, without "
  "failing requests.")

H3("1.4 Objectives of the Project")
table("Table 1.2: Objectives mapped to the problem statement", ["#", "Objective", "Requirement", "Chapter"], [
    ["O1", "Build a working online quiz application: students, countdown timer, scoring, leaderboard, admin area", "Concept", "5.1"],
    ["O2", "Package the application as a small, secure Docker image", "Docker", "5.2"],
    ["O3", "Run several replicas on Kubernetes behind one Service, with health checks and self-healing", "Kubernetes", "5.3"],
    ["O4", "Deploy the whole environment with one idempotent Ansible playbook", "Ansible", "5.4"],
    ["O5", "Scale replicas automatically under load from simulated students, and back down afterwards", "Extension", "6"],
    ["O6", "Verify every change automatically with a CI pipeline, and prove the behaviour with measured runs", "All", "7, 8"],
], [0.5, 3.9, 1.1, 0.7])

H3("1.5 Scope of the Project")
P("**In scope:** a single-choice multiple-choice quiz platform with a student flow and an "
  "admin area; its container image; its deployment as several replicas on a single-node "
  "minikube Kubernetes cluster on a Linux host; Ansible automation of the full set-up; CPU-based "
  "horizontal pod autoscaling demonstrated with simulated students generated by Locust; "
  "Prometheus and Grafana monitoring; and a GitHub Actions CI pipeline that also publishes the "
  "image to a container registry.")
P("**Out of scope:** multi-node production storage (the SQLite database on a shared volume is "
  "valid only on a single node), real student accounts and single sign-on, question types other "
  "than single-choice, proctoring, and deployment to a public cloud. These are listed as future "
  "work in Chapter 10.")

# ===================== 2. Literature Survey =================================
chapter("2. Literature Survey / Related Work")
H3("2.1 Evolution of DevOps Tools and Practices")
P("Early web systems were deployed by hand: an administrator logged in to each server, "
  "installed packages and copied files, which made every server slightly different and every "
  "deployment risky. Configuration-management tools such as CFEngine, Puppet (2005), Chef (2009) "
  "and Ansible (2012) replaced these manual steps with declarative descriptions of the desired "
  "state. Virtual machines then made servers disposable, and containers, popularised by Docker "
  "in 2013, made the application package itself portable and fast to start [3].")
P("Once applications were shipped as many small containers, a scheduler was needed to place "
  "them on machines, restart them when they failed and change their number. Google's internal "
  "Borg system did this at large scale for over a decade [1], and its lessons were carried into "
  "Kubernetes, released as open source in 2014 [2]. Bass, Weber and Zhu describe DevOps as the "
  "combination of these tools with practices such as continuous integration, deployment "
  "pipelines and monitoring, aimed at reducing the time between a change and its safe use in "
  "production [5]. Morris describes the same shift for infrastructure: servers and clusters are "
  "defined in version-controlled code and rebuilt rather than repaired [11].")

H3("2.2 Containerization with Docker \u2013 Prior Studies")
P("Merkel describes Docker as a way to package an application with all its dependencies into "
  "a lightweight image that runs the same way on a developer's laptop and on a server, using "
  "Linux kernel features (namespaces for isolation and control groups for resource limits) "
  "instead of a full virtual machine [3]. Felter et al. compared virtual machines with Linux "
  "containers and found that containers match or exceed virtual-machine performance in almost "
  "all of their tests, because they avoid the overhead of a second operating-system kernel [10]. "
  "These two properties, a consistent environment and low overhead, are what make it practical "
  "to run many replicas of one application on a single laptop, as this project does.")

H3("2.3 Container Orchestration using Kubernetes")
P("Kubernetes manages containers through declared desired state: the user states, for example, "
  "that a Deployment should keep at least three healthy pods, and controllers continually compare "
  "this with the actual state and correct any difference [2]. A Service gives the changing set "
  "of pods one stable address and spreads connections over them. The HorizontalPodAutoscaler "
  "(HPA) adjusts the number of replicas from observed metrics such as CPU utilisation [6].")
P("Lorido-Botran et al. review auto-scaling techniques for cloud applications and classify them "
  "into reactive, threshold-based rules and predictive approaches based on time series, queueing "
  "models or control theory [4]. The Kubernetes HPA is a reactive, threshold-based scaler with "
  "configurable stabilisation windows to prevent oscillation. The review also notes that the "
  "quality of a scaling policy depends on a realistic workload, which is why this project "
  "measured the cost of a request and generated load from simulated students rather than from a "
  "synthetic CPU loop.")

H3("2.4 Infrastructure Automation using Ansible")
P("Ansible is an agentless automation tool: a control node connects to target hosts (or, as "
  "here, to the local machine and the Kubernetes API) and runs tasks described in YAML playbooks "
  "[7]. Its modules are designed to be idempotent: each task checks the current state and acts "
  "only if it differs from the desired state, so a playbook can be run repeatedly and safely. "
  "Roles group related tasks into reusable units, and collections such as `kubernetes.core` add "
  "modules that apply Kubernetes manifests and Helm charts. Infrastructure-as-Code practice "
  "[11] treats a successful second run that reports no changes as the test that the automation "
  "really describes the system.")

H3("2.5 Gaps Identified in Existing Systems")
P("A review of how small online-quiz deployments and classroom autoscaling demonstrations are "
  "typically built showed the gaps in Table 2.1, which this project set out to close.")
table("Table 2.1: Gaps identified and how KubeQuiz addresses them", ["Gap observed", "How KubeQuiz addresses it"], [
    ["Quiz portals for a class often run as one server process; a crash or overload stops the examination for everyone",
     "At least 3 stateless replicas behind a Service; failed pods are replaced automatically"],
    ["Deployments are manual and undocumented, so they cannot be repeated reliably",
     "One idempotent Ansible playbook builds the whole environment; a second run reports changed=0"],
    ["Autoscaling demonstrations commonly use a synthetic CPU-burning endpoint rather than realistic user behaviour",
     "Locust simulates students who log in, open quizzes, submit answers and view leaderboards"],
    ["Scaling demonstrations show the replica count rising but rarely check that new replicas actually receive traffic",
     "Submissions graded per pod are recorded and reported after every run; a keep-alive pinning problem was found and fixed this way"],
    ["Autoscaler settings are chosen by guesswork",
     "The CPU cost of a request was measured first and the pod CPU request chosen from it; the predicted pod count matched the observed one"],
], [3.1, 3.1])

# ===================== 3. System Architecture ===============================
chapter("3. System Architecture Overview")
H3("3.1 High-Level System Architecture Diagram")
P("Figure 3.1 shows the deployed system. Students reach the application through a Kubernetes "
  "Service exposed on NodePort 30080. The Service spreads connections over the pods of the "
  "`quiz-app` Deployment, which the HorizontalPodAutoscaler keeps between 3 and 10 replicas at "
  "an average CPU utilisation of 50%, using figures from metrics-server. All pods share one SQLite "
  "database on a PersistentVolumeClaim, which a one-time `db-init` Job creates and seeds. Locust "
  "generates simulated students inside the cluster, Prometheus scrapes every pod's `/metrics` "
  "endpoint and Grafana displays the results. Ansible, on the same Linux host, builds the image "
  "and applies all of these resources.")
figure("image4.png", "Figure 3.1: High-level architecture of KubeQuiz on the Linux host")

H3("3.2 DevOps Toolchain Architecture")
P("Everything runs on one Linux machine, in the layers shown in Figure 3.2. Docker Engine builds "
  "the application image and also runs the minikube node, which is itself a container; Kubernetes "
  "runs inside that node with containerd as its container runtime. Ansible, kubectl and Helm run "
  "directly on the host and reach the cluster through the local kubeconfig, so no SSH is needed.")
figure("image3.png", "Figure 3.2: Layers of the platform on the Linux host", width=5.8)
P("Table 3.1 places each tool at its stage of the DevOps life cycle.")
table("Table 3.1: The DevOps toolchain used", ["Stage", "Tool", "Use in KubeQuiz"], [
    ["Plan / code", "Git, GitHub", "One repository for code, infrastructure and documentation"],
    ["Build", "Docker Engine + buildx", "Multi-stage, non-root image `kubequiz:1.0.0`"],
    ["Test", "pytest, flake8, kubeconform, ansible-lint, shellcheck, kind", "Unit tests, static checks and an end-to-end test on a temporary cluster"],
    ["Release", "GitHub Container Registry (GHCR)", "Image published with version, commit and latest tags"],
    ["Deploy", "Ansible, kubectl, Helm", "`site.yml` deploys cluster, application, monitoring and load generator"],
    ["Operate", "Kubernetes (minikube), HPA, metrics-server", "Replicas, self-healing, rolling updates, autoscaling"],
    ["Monitor", "Prometheus, Grafana", "Request rate, CPU per pod, replicas and latency dashboard"],
    ["Load test", "Locust", "Simulated students for the scaling demonstration"],
], [1.1, 2.1, 3.0])

H3("3.3 CI/CD Pipeline Overview")
P("A GitHub Actions workflow runs on every push and pull request (Figure 3.3). The `test` and "
  "`infra-lint` jobs run in parallel; the `e2e` job then deploys the manifests to a temporary "
  "kind cluster and runs a smoke test with real load; finally, on the main branch only, the "
  "`publish` job pushes the image to GitHub Container Registry. The pipeline is described in "
  "detail in Chapter 7.")
figure("image9.png", "Figure 3.3: The GitHub Actions pipeline")

H3("3.4 Interaction Between Docker, Kubernetes, and Ansible")
P("The three tools have separate responsibilities and meet at well-defined points. A full "
  "deployment with `site.yml` proceeds as follows:")
steps([
    "**Ansible checks Docker.** The `prereqs` role confirms that the Docker daemon is reachable "
    "and installs pinned versions of minikube, kubectl and Helm into the user's home directory.",
    "**Ansible creates the cluster with Docker.** The `cluster` role starts minikube with the "
    "Docker driver, so the Kubernetes node runs as a Docker container, and enables metrics-server.",
    "**Docker builds the image.** The `build` role runs `docker build` on the host and, only if "
    "the image ID changed, copies the image into the cluster with `minikube image load`.",
    "**Kubernetes runs the containers.** The `deploy` role applies the manifests through the "
    "Kubernetes API (`kubernetes.core.k8s`). From then on Kubernetes, not Ansible, keeps the pods "
    "running, replaces failed ones and changes their number through the HPA.",
    "**Ansible adds the surrounding services.** The `monitoring` role installs Prometheus and "
    "Grafana with Helm, and the `loadtest` role deploys the Locust master and workers.",
])
P("In short, Docker produces the artefact, Kubernetes keeps it running at the right scale, and "
  "Ansible turns the whole sequence into one repeatable command.")

H3("3.5 Deployment Environment Description")
table("Table 3.2: Deployment environment", ["Item", "Specification"], [
    ["Target operating system", "Ubuntu 22.04 / 24.04 LTS or Linux Mint 21.x / 22.x, 64-bit"],
    ["Minimum hardware", "4 CPU cores, 8 GB RAM, 20 GB free disk; Internet access for the first run"],
    ["Container engine", "Docker Engine with the buildx and compose plugins"],
    ["Kubernetes cluster", "minikube v1.39.0 (Docker driver), Kubernetes v1.37.0, one node of 4 CPUs and 4,600 MB"],
    ["Namespaces", "`kubequiz` (application, Locust), `monitoring` (Prometheus, Grafana)"],
    ["Access", "Application on NodePort 30080; `scripts/port-forward.sh` maps the app to :8080, Locust to :8089 and Grafana to :3000"],
    ["Environment of the measured runs", "Ubuntu on WSL2 with Docker Desktop 29.8 (12 CPUs and about 8 GB RAM available to Docker); minikube node of 4 CPUs"],
    ["CI environment", "GitHub-hosted `ubuntu-latest` runners with a kind cluster"],
], [1.9, 4.3])

# ===================== 4. Technology Stack ==================================
chapter("4. Technology Stack")
H3("4.1 Operating System")
P("The project targets Linux: Ubuntu 22.04/24.04 LTS or Linux Mint 21/22. Linux runs Docker "
  "Engine natively, which minikube's Docker driver needs, and it is the operating system of the "
  "CI runners and of most production clusters, so the same scripts work in all three places. "
  "The repository forces LF line endings through `.gitattributes`, because Windows (CRLF) line "
  "endings break shell scripts inside Linux containers.")
H3("4.2 Version Control System (Git/GitHub)")
P("All work is kept in one Git repository hosted on GitHub (`pavannaik2004/KubeQuiz`, private). "
  "The `main` branch is the deployable branch: every push to it runs the full CI pipeline and "
  "publishes the image. Commit messages follow the Conventional Commits style (`feat:`, `fix:`, "
  "`docs:`), so the history reads as a log of the process. Because manifests, playbooks and "
  "dashboards are versioned with the code, any earlier state of the whole system can be "
  "rebuilt from a commit.")
H3("4.3 Containerization Tool \u2013 Docker")
P("Docker Engine with the buildx plugin builds the application image, and Docker Compose runs "
  "the application and a Locust container for local development. Docker was chosen because it "
  "is the de facto standard image format, it is required by minikube's Docker driver, and "
  "GitHub-hosted runners provide it out of the box.")
H3("4.4 Container Orchestration Platform \u2013 Kubernetes")
P("Kubernetes v1.37 runs on a single-node minikube v1.39 cluster, which uses containerd as its "
  "container runtime. minikube was chosen over kind and k3s for the main deployment because it "
  "has a one-command metrics-server add-on (needed by the HPA) and a convenient `image load` "
  "command; kind is used in CI because it starts quickly on a hosted runner. The same manifests "
  "run unchanged on both.")
H3("4.5 Configuration Management Tool \u2013 Ansible")
P("ansible-core 2.18 with the `kubernetes.core` 6.6 collection automates the deployment. It is "
  "installed into the user's home directory with uv, a single-binary Python package manager, "
  "because newer distributions block `pip install` into the system Python. Ansible was chosen "
  "because it is agentless, its playbooks are plain YAML, and `kubernetes.core` provides "
  "idempotent modules for both Kubernetes manifests and Helm charts.")
H3("4.6 CI/CD Tools (GitHub Actions)")
P("GitHub Actions runs the pipeline. Compared with Jenkins it needs no server to install or "
  "maintain, the workflow file lives in the same repository as the code, and the hosted runners "
  "already contain Docker, Python and Helm. GitHub Container Registry stores the published images "
  "next to the repository [12].")
H3("4.7 Monitoring and Logging Tools")
P("The `kube-prometheus-stack` Helm chart (version 93.1.0) installs Prometheus and Grafana, with "
  "slim values to fit a laptop: no Alertmanager, no node-exporter and no default dashboards. The "
  "application exposes metrics with `prometheus-flask-exporter`. For logging, Gunicorn writes "
  "access and error logs to standard output, which Kubernetes collects and `kubectl logs` "
  "displays per pod [9].")
table("Table 4.1: Technology stack with versions and reasons", ["Layer", "Choice (version)", "Reason"], [
    ["Application", "Python 3.12, Flask 3.0.3, Gunicorn 22.0.0", "Small, readable web stack; Gunicorn threads give predictable CPU per pod"],
    ["Database", "SQLite in WAL mode on a 1 GiB PVC", "No extra server to operate; WAL allows many readers with one writer"],
    ["Container", "Docker Engine, buildx; base `python:3.12-slim`", "Standard image format; small base image"],
    ["Orchestration", "minikube v1.39.0, Kubernetes v1.37.0", "Single-node cluster with metrics-server add-on"],
    ["Automation", "ansible-core 2.18.20, kubernetes.core 6.6, Helm v3.22.1", "Agentless, idempotent, Kubernetes-aware"],
    ["Monitoring", "kube-prometheus-stack 93.1.0 (Prometheus, Grafana)", "One chart, operator-managed scraping via ServiceMonitor"],
    ["Load testing", "Locust 2.31.8 (master + 2 workers)", "User behaviour written in Python; runs inside the cluster"],
    ["CI / registry", "GitHub Actions, kind, GHCR", "Hosted, in-repository pipeline with an end-to-end cluster test"],
], [1.2, 2.5, 2.5])

# ===================== 5. Implementation ====================================
chapter("5. Implementation Details")
H3("5.1 Application Setup")
H4("5.1.1 Application Description (Web Application)")
P("KubeQuiz is a Flask web application for timed multiple-choice quizzes. Table 5.1 lists the "
  "functions implemented.")
table("Table 5.1: Functional requirements implemented", ["ID", "Requirement"], [
    ["F1", "The home page lists every quiz with its question count and time limit"],
    ["F2", "A student enters a display name (2\u201332 characters) before starting a quiz"],
    ["F3", "The quiz page shows all questions with a countdown timer and submits automatically at zero"],
    ["F4", "The server enforces the time limit plus a 10-second grace period; a late submission scores 0"],
    ["F5", "The result page shows the score, the time taken and a per-question review"],
    ["F6", "Each quiz has a top-10 leaderboard, ranked by score and then by fastest time"],
    ["F7", "Every page footer shows the pod that served it, which makes load balancing visible"],
    ["F8", "Admin login (password from a Kubernetes Secret); admin forms are CSRF-protected"],
    ["F9", "The admin can create, edit and delete quizzes and add or delete questions (2\u20136 options)"],
    ["F10", "JSON API: `/api/info` (serving pod), `/api/quizzes`, `/api/stats`; health `/healthz`, `/readyz`; `/metrics`"],
    ["F11", "Three sample quizzes (Kubernetes 7, Docker 5, DevOps/Ansible 6 questions) are seeded on first deployment"],
], [0.6, 5.6])
P("Two design decisions make the application safe to run as many replicas:")
bullets([
    "**Stateless pods.** No per-student state is kept in a pod's memory. The student's name and "
    "the time the quiz was opened travel in a signed Flask session cookie. All pods share one "
    "`SECRET_KEY` from a Kubernetes Secret, so a cookie signed by one pod is accepted by every "
    "other pod, and opening a quiz and submitting it can land on different pods.",
    "**One shared database.** All pods use the same SQLite file on a persistent volume, in "
    "write-ahead-logging (WAL) mode with a 5-second busy timeout. Each attempt records "
    "`served_by`, the pod that graded it, which later proved which pods served traffic.",
])
table("Table 5.2: Database schema", ["Table", "Columns", "Purpose"], [
    ["quizzes", "id, title, description, time_limit_seconds, created_at", "One row per quiz"],
    ["questions", "id, quiz_id (FK, cascade), text, options (JSON array), correct_index", "Multiple-choice questions"],
    ["attempts", "id, quiz_id (FK), username, score, total, duration_seconds, answers (JSON), served_by, submitted_at", "One row per submitted attempt"],
], [1.0, 3.6, 1.6])
table("Table 5.3: Application modules (app/kubequiz)", ["Module", "Responsibility"], [
    ["`__init__.py`", "`create_app()` factory; configuration from environment variables; pod name in every page"],
    ["`db.py`", "SQLite access (WAL, busy timeout) and all query helpers"],
    ["`scoring.py`", "Pure functions that parse submitted answers and compute the score"],
    ["`seed.py`", "Seeds the three sample quizzes (18 questions); safe against concurrent seeders"],
    ["`metrics.py`", "Prometheus exporter with a per-app registry and quiz counters"],
    ["`routes/quiz.py`", "Student flow: name entry, quiz page with timer, submit, result, leaderboard"],
    ["`routes/admin.py`", "Admin login and quiz/question management with CSRF protection"],
    ["`routes/api.py`, `health.py`", "`/api/info`, `/api/quizzes`, `/api/stats`; `/healthz` and `/readyz`"],
], [1.9, 4.3])

H4("5.1.2 Source Code Repository Structure")
P("The repository keeps the application and every piece of infrastructure side by side:")
code("""
KubeQuiz/
|-- app/                  Flask app (kubequiz/), tests/, Dockerfile, gunicorn.conf.py
|-- loadtest/             locustfile.py  (simulated students)
|-- k8s/                  namespace, configmap, secret.example, pvc, db-init-job,
|   |                     deployment, service, hpa
|   |-- locust/           Locust master + workers, headless Job, demo settings
|   `-- monitoring/       ServiceMonitor
|-- monitoring/           Helm values and the Grafana dashboard JSON
|-- ansible/              site.yml, scale-demo.yml, teardown.yml, group_vars/, roles/
|-- scripts/              bootstrap, run-playbook, port-forward, watch-scaling,
|                         record-scaling, e2e-smoke
|-- docs/                 Linux run guide, PRD, measured results (CSV), reports
|-- .github/workflows/    ci.yml
`-- docker-compose.yml    local development stack
""")

H3("5.2 Docker Implementation")
H4("5.2.1 Docker Architecture Overview")
P("The Docker CLI sends build and run requests to the Docker daemon, which uses BuildKit "
  "(through the buildx plugin) to build images and containerd to run containers. Three uses of "
  "Docker appear in this project:")
bullets([
    "**Building** the application image on the host (by hand, by Ansible and by CI).",
    "**Local development** with Docker Compose: `docker-compose.yml` runs the application with "
    "a named volume and automatic seeding, plus an optional Locust container under the `load` "
    "profile.",
    "**Hosting the cluster:** minikube's Docker driver runs the Kubernetes node itself as a "
    "Docker container.",
])
H4("5.2.2 Dockerfile Design")
code("""
FROM python:3.12-slim AS build
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install -r requirements.txt

FROM python:3.12-slim
ARG APP_VERSION=1.0.0
LABEL org.opencontainers.image.version="${APP_VERSION}"
RUN groupadd --gid 10001 app \\
 && useradd --uid 10001 --gid app --no-create-home app \\
 && mkdir -p /data && chown app:app /data
COPY --from=build /venv /venv
WORKDIR /srv
COPY gunicorn.conf.py .
COPY kubequiz ./kubequiz
USER 10001
VOLUME ["/data"]
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \\
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz')"
CMD ["gunicorn", "-c", "gunicorn.conf.py", "kubequiz:create_app()"]
""")
bullets([
    "**Multi-stage build.** Dependencies are installed into a virtual environment in the first "
    "stage; the final stage copies only that environment and the code onto a fresh slim base, "
    "so no build tools reach the 206 MB image.",
    "**Non-root user.** The container runs as the fixed UID/GID 10001, which the Kubernetes "
    "`fsGroup` matches so the pod can write to the shared volume.",
    "**Health check without curl.** The slim image has no curl, so the health check uses "
    "Python's standard library.",
    "**Server.** Gunicorn runs one worker with four threads and a 20-second graceful timeout. "
    "One process keeps the Prometheus metrics simple and makes each pod's CPU rise clearly under "
    "load, which the autoscaler relies on.",
])
H4("5.2.3 Image Versioning and Tagging Strategy")
P("The application version is set once (`APP_VERSION`, currently 1.0.0) and passed to the build "
  "as a build argument, so it appears both in the image label and in `/api/info`. The tags used "
  "are listed in Table 5.4.")
table("Table 5.4: Image tags", ["Tag", "Where", "Purpose"], [
    ["`kubequiz:1.0.0`", "Local build, minikube, kind", "Version tag that the manifests reference; `imagePullPolicy: IfNotPresent`"],
    ["`ghcr.io/<owner>/kubequiz:1.0.0`", "GHCR (CI, main branch)", "Released version"],
    ["`ghcr.io/<owner>/kubequiz:sha-<commit>`", "GHCR", "Immutable tag that traces an image to the exact commit"],
    ["`ghcr.io/<owner>/kubequiz:latest`", "GHCR", "Most recent build of main"],
], [2.5, 1.6, 2.1])
P("Because the local tag does not change between builds, Ansible tracks the image **ID** "
  "instead: it stamps the ID as the annotation `kubequiz/image-id` on the pod template, so a new "
  "build triggers a rolling update and an unchanged build does not. Builds use "
  "`--provenance=false --sbom=false`; otherwise BuildKit embeds a timestamped attestation and "
  "every rebuild of identical code would produce a new ID.")
H4("5.2.4 Docker Registry Integration")
P("The CI `publish` job logs in to GitHub Container Registry with the workflow's built-in "
  "`GITHUB_TOKEN` and pushes the image with the tags above, using the GitHub Actions cache for "
  "build layers. It runs only after the end-to-end test has passed and only on the main branch. "
  "The local minikube cluster does not need a registry: the image is copied into the node with "
  "`minikube image load` (and into the CI kind cluster with `kind load docker-image`), which "
  "works offline and avoids registry credentials on the laptop.")

H3("5.3 Kubernetes Implementation")
H4("5.3.1 Kubernetes Cluster Setup")
P("A single-node cluster is created with minikube's Docker driver and the metrics-server add-on, "
  "which the HPA needs. Ansible's `cluster` role runs the equivalent of:")
code("""
minikube start --driver=docker --cpus=4 --memory=4600 \\
  --kubernetes-version=v1.37.0
minikube addons enable metrics-server
kubectl wait --for=condition=Ready node --all --timeout=180s
""")
H4("5.3.2 Pods, Deployments, and Services")
table("Table 5.5: Kubernetes resources (k8s/)", ["Resource", "Name", "Role"], [
    ["Namespace", "kubequiz", "Isolates all application resources"],
    ["ConfigMap", "quiz-config", "Non-secret settings (database path, time limit, threads)"],
    ["Secret", "quiz-secret", "`SECRET_KEY` and the admin password (created by Ansible)"],
    ["PersistentVolumeClaim", "quiz-data", "1 GiB shared volume for the SQLite database"],
    ["Job", "quiz-db-init", "Creates the schema and seeds the quizzes once, before the pods start"],
    ["Deployment", "quiz-app", "The application pods; rolling updates; probes; hardened security context"],
    ["Service", "quiz-app (NodePort 30080)", "One stable endpoint that balances connections across ready pods"],
    ["HorizontalPodAutoscaler", "quiz-app", "3 to 10 replicas at 50% average CPU"],
    ["ServiceMonitor", "quiz-app", "Tells Prometheus to scrape `/metrics`"],
], [1.7, 1.7, 2.8])
bullets([
    "**No `replicas:` field in the Deployment.** The HPA owns the replica count (minimum 3). A "
    "fixed value would be reset by every `kubectl apply` or Ansible run and fight the autoscaler.",
    "**Probes.** Startup and liveness probes on `/healthz`; a readiness probe on `/readyz` that "
    "also checks the database, so a pod that cannot reach the database is taken out of the "
    "Service without being restarted.",
    "**Resources.** Requests of 200m CPU and 128Mi memory, limits of 500m and 256Mi. The CPU "
    "request is the base against which the HPA's percentage is measured (Chapter 6).",
    "**Security.** `runAsNonRoot`, read-only root filesystem, all Linux capabilities dropped, no "
    "privilege escalation; secrets come only from the Secret.",
    "**Service.** Type NodePort on port 30080, selecting the pods by label; on a Linux host it is "
    "reachable directly at the minikube IP.",
])
P("Applied by hand (which is also how the CI end-to-end test applies them), the manifests go "
  "in dependency order:")
code("""
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/secret.example.yaml -f k8s/configmap.yaml -f k8s/pvc.yaml
kubectl apply -f k8s/db-init-job.yaml
kubectl -n kubequiz wait --for=condition=complete job/quiz-db-init
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml -f k8s/hpa.yaml
kubectl -n kubequiz get deploy,pods,svc,hpa -o wide
""")
H4("5.3.3 ConfigMaps and Secrets")
P("Configuration is injected into every pod as environment variables (`envFrom`), so the same "
  "image runs unchanged in Compose, minikube and kind. Non-secret settings come from the "
  "ConfigMap and secret values from the Secret (Table 5.6). The file `k8s/secret.example.yaml` "
  "holds placeholder values only; Ansible creates the real Secret from `group_vars`, so no real "
  "secret is stored in the `k8s/` directory.")
table("Table 5.6: Configuration keys", ["Source", "Key", "Value / meaning"], [
    ["ConfigMap", "`DB_PATH`", "`/data/quiz.db` on the shared volume"],
    ["ConfigMap", "`QUIZ_TIME_LIMIT`, `QUIZ_TIME_GRACE`", "300 s default time limit, 10 s grace period"],
    ["ConfigMap", "`GUNICORN_THREADS`", "4 threads per pod"],
    ["ConfigMap", "`LOG_LEVEL`, `METRICS_ENABLED`", "`info`, `true`"],
    ["Secret", "`SECRET_KEY`", "Signs session cookies; identical for every replica"],
    ["Secret", "`ADMIN_PASSWORD`", "Password for the admin area"],
    ["Downward API", "`POD_NAME`", "The pod's own name, shown in page footers and `/api/info`"],
], [1.2, 2.3, 2.7])
H4("5.3.4 Horizontal Pod Autoscaling")
code("""
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata: {name: quiz-app, namespace: kubequiz}
spec:
  scaleTargetRef: {apiVersion: apps/v1, kind: Deployment, name: quiz-app}
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource: {name: cpu, target: {type: Utilization, averageUtilization: 50}}
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies: [{type: Percent, value: 100, periodSeconds: 15},
                 {type: Pods, value: 4, periodSeconds: 15}]
    scaleDown:
      stabilizationWindowSeconds: 60
      policies: [{type: Percent, value: 50, periodSeconds: 30}]
""")
bullets([
    "**Scale-up** happens without waiting: up to double the pods or four more pods every 15 "
    "seconds, whichever is larger, so capacity arrives quickly when an examination opens.",
    "**Scale-down** waits for a 60-second stabilisation window (shortened from the default 300 "
    "seconds so the demonstration finishes in minutes) and removes at most half of the pods every "
    "30 seconds, to avoid oscillation.",
    "**Minimum 3 replicas** keep the service available through the loss of a pod even when idle.",
])
P("How the 50% target and the 200m request were chosen, and how the autoscaler behaved under "
  "simulated students, is described in Chapter 6.")
H4("5.3.5 Rolling Updates and Rollbacks")
P("The Deployment uses the `RollingUpdate` strategy with `maxUnavailable: 0` and `maxSurge: 1`: "
  "a new pod is started and must pass its readiness probe before an old pod is removed, so "
  "capacity never drops during an update. Each pod has a 5-second `preStop` pause, so the Service "
  "stops sending it traffic before it shuts down, and Gunicorn's 20-second graceful timeout lets "
  "in-flight requests finish. `revisionHistoryLimit: 5` keeps the last five ReplicaSets, which "
  "makes rollback possible. An update is started by Ansible when the image ID changes (Section "
  "5.2.3), and can be followed or reversed with:")
code("""
kubectl -n kubequiz rollout status deployment/quiz-app
kubectl -n kubequiz rollout history deployment/quiz-app
kubectl -n kubequiz rollout undo deployment/quiz-app          # back one revision
kubectl -n kubequiz rollout undo deployment/quiz-app --to-revision=2
""")

H3("5.4 Ansible Automation")
H4("5.4.1 Ansible Architecture and Inventory")
P("The control node and the target are the same Linux machine. Ansible talks to Kubernetes "
  "through the local kubeconfig with the `kubernetes.core` collection, so no SSH is involved. "
  "The inventory therefore contains a single local host:")
code("""
[local]
localhost ansible_connection=local ansible_python_interpreter="{{ ansible_playbook_python }}"
""")
P("All settings live in `ansible/group_vars/all.yml`: pinned tool versions, cluster size, image "
  "name and version, the admin password and secret key, monitoring options and the load profile "
  "for the demonstration. `scripts/run-playbook.sh` sets `ANSIBLE_CONFIG` to the repository's "
  "`ansible.cfg` and puts `~/.local/bin` on the PATH, so the playbooks behave the same from any "
  "shell.")
H4("5.4.2 Playbook Design")
P("`site.yml` applies six roles in order (Figure 5.1). Each role has a tag, so a part of the "
  "deployment can be re-run on its own, and the monitoring and load-test roles can be switched "
  "off with variables. Two further playbooks complete the automation: `scale-demo.yml` runs the "
  "scaling demonstration and `teardown.yml` removes the application and monitoring, or the whole "
  "cluster with `-e destroy_cluster=true`.")
code("""
- name: Deploy KubeQuiz to minikube
  hosts: local
  gather_facts: true
  environment:
    PATH: "{{ local_bin }}:{{ ansible_env.PATH }}"
  roles:
    - {role: prereqs,    tags: [prereqs]}
    - {role: cluster,    tags: [cluster]}
    - {role: build,      tags: [build, deploy]}
    - {role: deploy,     tags: [deploy]}
    - {role: monitoring, tags: [monitoring], when: enable_monitoring | bool}
    - {role: loadtest,   tags: [loadtest],   when: enable_loadtest | bool}
""")
figure("image5.png", "Figure 5.1: Ansible roles in site.yml and the supporting playbooks")
H4("5.4.3 Roles and Tasks")
table("Table 5.7: What each role does", ["Role", "Tasks"], [
    ["prereqs", "Checks that Docker is reachable; downloads pinned minikube, kubectl and Helm with checksum verification into `~/.local/share/kubequiz-tools/`; links them into `~/.local/bin`"],
    ["cluster", "Starts minikube (Docker driver, 4 CPUs, 4,600 MB, Kubernetes v1.37.0) only if it is not running; enables metrics-server; waits for the node and metrics-server"],
    ["build", "Builds `kubequiz:1.0.0` without attestations; loads it into minikube only when its ID differs from the deployed one"],
    ["deploy", "Namespace, Secret, ConfigMap, PVC, db-init Job (once), Deployment, Service, HPA; stamps the image ID on the pod template; waits for 3 ready pods"],
    ["monitoring", "Installs kube-prometheus-stack with Helm from its OCI registry, the Grafana dashboard ConfigMap and the ServiceMonitor"],
    ["loadtest", "Creates the locustfile ConfigMap from `loadtest/locustfile.py`, and the Locust master with two workers"],
], [1.1, 5.1])
P("No role uses `become`: everything Ansible installs goes into the user's home directory, so "
  "the playbook never needs the root password.")
H4("5.4.4 Automating Docker Installation")
P("Docker Engine is the one prerequisite that needs root, so it is installed once from Docker's "
  "official apt repository [8], and the playbooks themselves run without root. The repository line "
  "reads `UBUNTU_CODENAME` from `/etc/os-release`, so the same commands work on Linux Mint:")
code("""
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \\
  https://download.docker.com/linux/ubuntu \\
  $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}") stable" \\
  | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io \\
     docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"         # log out and in again
bash scripts/bootstrap.sh               # uv, ansible-core 2.18, kubernetes.core
""")
P("From there on the automation takes over: `bootstrap.sh` checks Docker and buildx and "
  "installs the Ansible control node, and the `prereqs` role fails early with a clear message if "
  "the Docker daemon is not reachable.")
H4("5.4.5 Automating Kubernetes Cluster Setup")
P("The `cluster` role reads `minikube status` first and starts the cluster only if it is not "
  "already running, so re-runs are fast and report no change. It then lists the minikube add-ons "
  "and enables metrics-server only if it is disabled, waits for the node to become Ready, and "
  "waits for the metrics-server Deployment to become available, because the HPA cannot read CPU "
  "figures until it is.")
H4("5.4.6 Application Deployment using Ansible")
P("The `deploy` role applies the same files in `k8s/` that can be applied by hand; only the "
  "Secret is generated from variables. The db-init Job is created only if it does not already "
  "exist, because a Job's pod template cannot be changed once created and the seed only has to "
  "run once per volume. The role finishes by waiting until three application pods are ready. The "
  "whole deployment is run with:")
code("""
cd ~/KubeQuiz
bash scripts/run-playbook.sh site.yml                       # full deployment
bash scripts/run-playbook.sh site.yml                       # again: idempotency check
bash scripts/run-playbook.sh site.yml --tags deploy         # application only
bash scripts/run-playbook.sh site.yml -e enable_monitoring=false
bash scripts/run-playbook.sh teardown.yml
""")
P("Running the automation against a real cluster exposed problems that static checks could not. "
  "The first live deployment needed six attempts; each problem was fixed in the automation itself "
  "so that later runs are reliable (Table 5.8). After the fixes, two consecutive runs of "
  "`site.yml` both ended with `ok=36 changed=0 failed=0`.")
table("Table 5.8: Problems found during live runs and how they were fixed", ["Problem", "Cause", "Resolution"], [
    ["Downloads failed intermittently", "TLS timeouts, connection resets and HTTP 504 from GitHub release downloads", "60-second timeouts with retries; downloads skipped when the versioned binary exists; Helm chart installed from its OCI registry"],
    ["Image build inside minikube failed", "minikube v1.39 defaults to containerd, so `minikube docker-env` builds do not work", "Build with the host's Docker, then `minikube image load`"],
    ["Grafana pod killed", "Out of memory at a 256Mi limit", "Limit raised to 512Mi (request 256Mi)"],
    ["Second run reported changed=3", "BuildKit's timestamped provenance attestation gave every rebuild a new image ID; the Helm values file was compared as changed", "`--provenance=false --sbom=false`; load and roll only when the image ID differs; Helm values passed inline"],
], [1.6, 2.3, 2.3])

# ===================== 6. Extension: scaling ================================
chapter("6. Horizontal Scaling with Simulated Users (Extension)")
P("This chapter covers the extension in the problem statement: the number of replicas must "
  "follow the number of active students automatically, adding pods when a simulated examination "
  "starts, spreading the load over them and removing them when it ends, without failed requests.")
H3("6.1 Measuring the Cost of a Request")
P("The HPA measures CPU as a percentage of each pod's CPU **request**, so the request decides how "
  "many pods a given load needs. Before choosing it, the application was measured with Docker "
  "Compose: 100 Locust users produced 94.7 requests per second at about 340 millicores, or about "
  "3.6 millicores per request.")
P("With a first draft value of 100m and a 50% target, one pod would be full at about 14 requests "
  "per second, and 300 students would have asked for about 20 pods, pinning the HPA at its "
  "10-pod maximum; the demonstration would only ever show the limit. The request was therefore "
  "raised to 200m. Each pod then handles about 100m of work, roughly 28 requests per second or "
  "one pod per 30 simulated students, which predicts about **7 pods for 200 students**, safely "
  "below the maximum.")
H3("6.2 Simulating the Students")
P("The Locust user class `QuizTaker` models one student. Each simulated student logs in with a "
  "random name and then repeatedly opens a random quiz, waits one to three seconds, submits "
  "random answers (which also loads the result page) and, 30% of the time, opens the "
  "leaderboard; it also sometimes loads the home page and `/api/info`. Taking quizzes is weighted "
  "four times higher than the other actions, as in a real examination. Locust runs inside the "
  "cluster, as a master with two workers for interactive use and as a headless Job for the "
  "automated demonstration.")
H3("6.3 Running the Demonstration")
code("""
# terminal 1: live HPA, pod CPU and pods
bash scripts/watch-scaling.sh
# terminal 2: 200 simulated students, +10 per second, for 5 minutes
bash scripts/run-playbook.sh scale-demo.yml
# optional: record the HPA timeline as CSV
bash scripts/record-scaling.sh 600 20 > docs/results/run.csv
""")
P("`scale-demo.yml` writes the load profile, starts the headless Locust Job, waits until the HPA "
  "reaches at least 5 replicas, prints the Locust totals and the number of quiz submissions "
  "graded by each pod during the run, and finally waits until the HPA is back at its minimum of "
  "3. Both runs below used a minikube node with 4 CPUs.")
H3("6.4 Run 1: Scaling Worked, but New Pods Stayed Idle")
P("In the first run the HPA reacted correctly: average CPU rose to 91% and it scaled from 3 to 6 "
  "pods (Figure 6.1). CPU then stayed at about 54% instead of settling at 50%. Prometheus showed "
  "why: over the test window the three original pods served 21,441, 28,691 and 21,568 requests, "
  "while the three new pods served none. The 54% average came from three pods at about 108% and "
  "three idle pods.")
figure("image6.png", "Figure 6.1: Run 1 \u2013 CPU utilisation and ready pods over time", width=6.0)
P("**Root cause.** A Kubernetes Service (kube-proxy) chooses a backend pod when a TCP connection "
  "is opened, not for each HTTP request. Every simulated student opened a keep-alive connection "
  "at the start of the test, when only three pods existed, and reused it for every later request, "
  "so pods added later received no connections.")
H3("6.5 Fixing the Load Generator")
P("Real browsers close idle connections between activities, so the simulation was made more "
  "realistic rather than the cluster changed: each simulated student now closes its pooled "
  "connection at the start of every quiz attempt while keeping its session cookie "
  "(`self.client.close()`). The demonstration playbook was also extended to print the submissions "
  "graded by each pod, so the spread of traffic is visible in every run.")
H3("6.6 Run 2: Autoscaling as Intended")
P("The second run (Figure 6.2) shows the intended behaviour. CPU spiked to 129% of the request; "
  "the HPA set the desired count to 7 and all 7 pods were ready within about 20 seconds, exactly "
  "as predicted in Section 6.1. Average CPU then fell to 70% and settled at the 50% target for the "
  "rest of the load. When the test ended, the HPA waited out its 60-second window and scaled in "
  "from 7 to 6 and then to 3 pods.")
figure("image7.png", "Figure 6.2: Run 2 \u2013 CPU utilisation and ready pods over time", width=6.0)
P("All seven pods now served traffic (Figure 6.3). The original pods graded more submissions "
  "only because they were serving for the whole test, including the period before the scale-out.")
figure("image8.png", "Figure 6.3: Quiz submissions graded by each pod in run 2", width=6.0)
table("Table 6.1: Measured results of the two scaling runs", ["Metric", "Run 1: keep-alive", "Run 2: reconnect per attempt"], [
    ["Replicas", "3 \u2192 6 \u2192 3", "3 \u2192 7 \u2192 3"],
    ["Pods that served traffic", "3 of 6", "7 of 7"],
    ["Requests / failures", "52,362 / 0", "53,310 / 0"],
    ["Throughput", "174.7 req/s", "177.9 req/s"],
    ["Median / p95 latency", "8 / 78 ms", "10 / 97 ms"],
    ["p99 / maximum latency", "1,100 / 3,200 ms", "470 / 1,754 ms"],
    ["Average CPU after scale-out", "about 54% (3 pods saturated)", "50% (at target)"],
], [2.2, 2.0, 2.0])
H3("6.7 Monitoring the Scaling")
P("Each pod exposes Prometheus metrics grouped by URL rule (so each quiz id does not create a "
  "new time series), plus application counters such as quiz submissions; the health-probe and "
  "metrics paths are excluded, so the request rate shows only real traffic. The Grafana dashboard "
  "**KubeQuiz: scaling overview** has nine panels: ready replicas; requests per second; average "
  "CPU against the 50% HPA target; quiz submissions per minute; 5xx errors; replicas over time "
  "(current, desired, maximum); CPU per pod; requests per second per pod; and p50/p95 latency. "
  "The per-pod request panel is what revealed the idle pods in run 1.")
screenshot("Grafana dashboard 'KubeQuiz: scaling overview' and watch-scaling.sh with the HPA at "
           "6\u20137 replicas while scale-demo.yml runs; Locust statistics page",
           "Figure 6.4: Scale-out seen live \u2013 Grafana, watch-scaling.sh and Locust (screenshot)")
H3("6.8 Observations")
bullets([
    "Scaling the replica count is not enough by itself: traffic must also reach the new replicas. "
    "Fixing the connection behaviour cut p99 latency by 57% (1,100 ms to 470 ms) and the maximum "
    "by 45% at practically the same throughput. The median rose slightly, from 8 to 10 ms, "
    "because of the extra TCP handshakes.",
    "Measuring the CPU cost per request before choosing the pod request made the autoscaler "
    "predictable: the predicted 7 pods for 200 students matched the observed 7.",
    "In production the same connection problem is handled with shorter server keep-alive timeouts "
    "or with request-level (L7) load balancing through an Ingress controller or a service mesh.",
])

# ===================== 7. CI/CD ============================================
chapter("7. CI/CD Pipeline Design")
H3("7.1 Continuous Integration Workflow")
P("The workflow `.github/workflows/ci.yml` runs on every push to `main`, on every pull request "
  "and on manual dispatch. A concurrency group cancels an older run of the same branch when a "
  "newer commit arrives, and the workflow token has read-only permissions except in the publish "
  "job. The four jobs and their dependencies are shown in Figure 3.3 and listed in Table 7.1.")
table("Table 7.1: CI jobs and what they check", ["Job", "Runs after", "What it checks"], [
    ["test", "\u2013", "flake8 and the 22 pytest tests"],
    ["infra-lint", "\u2013", "kubeconform in strict mode on all manifests; `ansible-playbook --syntax-check` on the three playbooks; ansible-lint; shellcheck; Grafana dashboard JSON"],
    ["e2e", "test, infra-lint", "Builds the image, creates a temporary kind cluster, loads the image and runs `scripts/e2e-smoke.sh`"],
    ["publish", "e2e (main only)", "Pushes the image to GHCR tagged with the version, the commit SHA and latest"],
], [1.0, 1.3, 3.9])
H3("7.2 Automated Testing")
P("Unit and integration tests use pytest with Flask's test client against a temporary database "
  "(Table 7.2).")
table("Table 7.2: Automated test suite (22 tests, all passing)", ["File", "Tests", "What is verified"], [
    ["`test_scoring.py`", "3", "All-correct scoring; unanswered and wrong answers; rejection of out-of-range or malformed answers"],
    ["`test_quiz_flow.py`", "8", "Home page lists quizzes; name validation; answers hidden on the quiz page; full attempt; late submission scores 0; a submission accepted by a second app instance (statelessness); unknown quiz returns 404"],
    ["`test_admin.py`", "6", "Login required; wrong password; POST without CSRF token rejected; create a quiz, add a question and take it; invalid question rejected; delete a quiz"],
    ["`test_health_api.py`", "5", "`/healthz`; `/readyz`, including failure when the database is unusable; `/api/info`, `/api/stats`; `/metrics`"],
], [1.6, 0.6, 4.0])
P("The statelessness test matters most for this project: it creates two independent application "
  "instances that share only the database and the secret key, starts a quiz on the first and "
  "submits it on the second, exactly as two pods would. Testing also found a real defect: an "
  "admin POST without a CSRF token was accepted when the session contained no token, because an "
  "empty value matched the empty default. Such requests are now rejected, and a test guards "
  "against regression.")
P("The end-to-end smoke test (`scripts/e2e-smoke.sh`) deploys the manifests to the kind cluster "
  "and checks that the seed Job completes, that 3 replicas become ready, that 40 in-cluster "
  "requests through the Service reach at least two different pods, that a 30-second Locust run "
  "with 20 users has zero failures, and that the attempts were stored in the shared database.")
H3("7.3 Continuous Deployment Strategy")
P("The pipeline implements **continuous delivery**: every commit on `main` that passes all tests "
  "produces a published, versioned image in GHCR. The final step onto the cluster is one "
  "command, `bash scripts/run-playbook.sh site.yml`, run by the operator, because the target is a "
  "minikube cluster on a laptop that GitHub-hosted runners cannot reach. That command is safe to "
  "run at any time: it rebuilds and loads the image only if it changed, and the change reaches "
  "the pods as a zero-downtime rolling update (Section 5.3.5). Moving to fully automatic "
  "deployment would need either a self-hosted runner next to the cluster or a GitOps controller "
  "such as Argo CD watching the repository; this is listed as future work.")
H3("7.4 Pipeline Configuration Files")
P("The pipeline is one file, `.github/workflows/ci.yml`. The publish job, which ties the pipeline "
  "to the registry, is shown below.")
code("""
  publish:
    name: Build & push image (GHCR)
    needs: [e2e]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions: {contents: read, packages: write}
    steps:
      - uses: actions/checkout@v7
      - uses: docker/setup-buildx-action@v4
      - uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - id: meta
        uses: docker/metadata-action@v6
        with:
          images: ghcr.io/${{ github.repository_owner }}/${{ env.IMAGE_NAME }}
          tags: |
            type=raw,value=${{ env.APP_VERSION }}
            type=sha,prefix=sha-
            type=raw,value=latest
      - uses: docker/build-push-action@v7
        with:
          context: app
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
""")
H3("7.5 End-to-End Deployment Flow")
steps([
    "A change is committed and pushed to GitHub.",
    "The `test` and `infra-lint` jobs run in parallel; any failure stops the pipeline.",
    "The `e2e` job deploys the change to a temporary kind cluster and runs the smoke test with "
    "real load.",
    "On `main`, the `publish` job pushes the image to GHCR with version, commit and latest tags.",
    "The operator runs `bash scripts/run-playbook.sh site.yml` on the Linux host.",
    "Ansible rebuilds the image, notices the new image ID, loads it into minikube and updates the "
    "pod-template annotation.",
    "Kubernetes performs a rolling update, one pod at a time, with no loss of capacity.",
    "The HPA keeps adjusting the replica count to the load, and Grafana shows the result.",
])

# ===================== 8. Results ==========================================
chapter("8. Results and Screenshots")
P("This chapter collects the results of each part of the system. Measured figures are taken from "
  "the recorded runs in `docs/results/` and from the CI logs. The screenshot frames are to be "
  "filled from a live run on the Linux host, following the checklist in `docs/LINUX_RUN_GUIDE.md`.")
H3("8.1 Docker Image Build Output")
table("Table 8.1: Results of the containerisation phase", ["Check", "Observed result"], [
    ["Image size", "206 MB (`python:3.12-slim` base)"],
    ["Container health", "Docker reports the container as healthy"],
    ["User inside the container", "uid=10001 (non-root)"],
    ["Seeded data", "`/api/stats`: 3 quizzes, 18 questions"],
    ["Load test, 30 users for 30 s", "882 requests, 0 failures, median 4 ms, p95 28 ms"],
    ["Load test, 100 users for 60 s", "5,646 requests, 0 failures, 94.7 requests/s, median 6 ms; about 34% of one CPU core"],
], [2.2, 4.0])
screenshot("Terminal: docker build -t kubequiz:1.0.0 app/, docker images kubequiz, "
           "docker ps showing (healthy)",
           "Figure 8.1: Docker image build and the container running healthy (screenshot)")
H3("8.2 Kubernetes Deployment Status")
P("After `site.yml`, the `kubequiz` namespace holds the `quiz-app` Deployment with 3/3 pods "
  "ready, the NodePort Service, the completed `quiz-db-init` Job and the HPA reporting "
  "`cpu: 0%/50%` at idle; Prometheus, Grafana, the operator and kube-state-metrics run in the "
  "`monitoring` namespace.")
screenshot("Terminal: kubectl -n kubequiz get deploy,pods,svc,hpa -o wide; "
           "kubectl -n monitoring get pods",
           "Figure 8.2: Three replicas running behind the Service (screenshot)")
H3("8.3 Service Access and Load Balancing")
P("Each new TCP connection to the Service can land on a different pod, so successive `curl` "
  "requests to the NodePort are answered by different pods. In the CI end-to-end test, 40 "
  "in-cluster requests through the Service were answered by 3 distinct pods, and in scaling run 2 "
  "all 7 pods graded submissions (Figure 6.3). Deleting a pod makes the Deployment create a "
  "replacement within seconds while requests through the Service keep returning HTTP 200. Note "
  "that `kubectl port-forward` tunnels to a single pod, so load balancing must be shown through "
  "the NodePort rather than through the port-forward.")
code("""
URL=$(minikube service quiz-app -n kubequiz --url)
for i in $(seq 10); do curl -s "$URL/api/info"; echo; done
kubectl -n kubequiz delete pod <one-quiz-app-pod>; kubectl -n kubequiz get pods -w
""")
screenshot("Browser: home page with the pod name in the footer, a quiz with the timer, the result "
           "review and the leaderboard",
           "Figure 8.3: The quiz application served through the Service (screenshot)")
screenshot("Terminal: the curl /api/info loop showing different pod names; a deleted pod and its "
           "replacement in kubectl get pods -w",
           "Figure 8.4: Load balancing and self-healing (screenshot)")
H3("8.4 Ansible Playbook Execution Output")
table("Table 8.2: Results of the automation phase", ["Check", "Expected", "Observed"], [
    ["Static checks", "Valid playbooks", "`--syntax-check` passes for all three playbooks; ansible-lint clean"],
    ["First run of `site.yml`", "Complete deployment", "All six roles succeed; 3/3 application pods ready; HPA reports CPU; Prometheus, Grafana and Locust running"],
    ["Second run of `site.yml`", "Nothing changes", "`ok=36 changed=0 failed=0`"],
    ["`scale-demo.yml`", "Scale out and back in", "3 \u2192 7 \u2192 3 pods; submissions printed per pod (run 2)"],
], [1.7, 1.5, 3.0])
screenshot("Terminal: PLAY RECAP of two consecutive runs of bash scripts/run-playbook.sh site.yml "
           "(second run changed=0)",
           "Figure 8.5: site.yml recap \u2013 first run and idempotent second run (screenshot)")
H3("8.5 CI/CD Pipeline Execution Results")
table("Table 8.3: CI and end-to-end test results", ["Test", "Expected", "Observed"], [
    ["Unit tests and lint", "All pass", "22 passed; flake8 clean"],
    ["Manifest validation", "All manifests valid", "13 of 13 valid (kubeconform strict); the ServiceMonitor is skipped as a custom resource"],
    ["End-to-end on kind", "Seeded database, 3 ready replicas, \u2265 2 pods answer, 0 Locust failures", "3 quizzes seeded; `/api/info` answered by 3 distinct pods; 593 Locust requests, 0 failures; 200 attempts stored"],
    ["Pipeline", "All jobs green", "All four jobs succeeded (runs 42564326187 and 42571166261); image published to GHCR"],
    ["Scaling runs", "Scale out, serve, scale in, no failures", "105,672 requests in total across both runs, 0 failures (Table 6.1)"],
], [1.5, 2.0, 2.7])
screenshot("GitHub Actions: the CI run with test, infra-lint, e2e and publish all green; "
           "the kubequiz package in GHCR",
           "Figure 8.6: GitHub Actions pipeline run (screenshot)")

# ===================== 9. Advantages / Limitations =========================
chapter("9. Advantages and Limitations")
H3("9.1 Benefits of Docker + Kubernetes + Ansible Integration")
bullets([
    "**Consistency.** The same image runs in Docker Compose, in the CI kind cluster and in "
    "minikube, so a test that passes in CI tests what is deployed.",
    "**Availability.** At least three replicas with readiness probes and self-healing mean that "
    "the failure of one pod does not interrupt an examination.",
    "**Elasticity.** The HPA added pods within about 20 seconds of the load arriving and removed "
    "them afterwards, so capacity follows demand instead of being sized for the peak.",
    "**Repeatability.** One idempotent playbook rebuilds the full environment, including "
    "monitoring and the load generator, on any Linux machine with Docker.",
    "**Zero-downtime change.** Rolling updates with `maxUnavailable: 0`, pre-stop pauses and "
    "graceful shutdown let a new version replace the old one while students are taking quizzes.",
    "**Evidence.** CI, Prometheus and Grafana turn claims about the system into measurements; two "
    "design changes came directly from measured data.",
])
H3("9.2 Limitations and Challenges Faced")
table("Table 9.1: Current limitations", ["Limitation", "Effect", "Remedy"], [
    ["SQLite on a shared volume", "Valid on a single node only; one writer at a time", "PostgreSQL as a separate service"],
    ["Single-node minikube cluster", "No protection against node failure; capacity of one laptop", "Managed multi-node cluster with cluster autoscaling"],
    ["Secrets in plain text in `group_vars`", "Acceptable for a local demonstration only", "Ansible Vault or an external secret store"],
    ["CPU-only autoscaling", "Does not react to request rate or latency directly", "Custom-metric autoscaling from Prometheus"],
    ["NodePort without TLS", "No host names or HTTPS; connection-level balancing", "Ingress controller with TLS and L7 balancing"],
    ["Manual final deployment step", "Delivery is automatic, deployment is one command", "Self-hosted runner or GitOps (Argo CD)"],
], [1.9, 2.3, 2.0])
P("The main challenges met during the work were:")
bullets([
    "**Unreliable downloads** of tools and charts during the first live deployment, solved with "
    "timeouts, retries, skip-if-present logic and the chart's OCI registry.",
    "**A changed default runtime** in minikube v1.39 (containerd), which broke in-cluster image "
    "builds; solved by building on the host and loading the image.",
    "**Idempotency** that failed on a hidden timestamp in the image attestation; solved by "
    "disabling attestations and comparing image IDs.",
    "**Keep-alive pinning,** which left new pods idle in the first scaling run; found through "
    "per-pod metrics and solved by reconnecting per quiz attempt.",
    "**Fitting the stack on a laptop:** Grafana needed a higher memory limit, and the monitoring "
    "chart was slimmed to its essential components.",
])

# ===================== 10. Conclusion ======================================
chapter("10. Conclusion")
H3("10.1 Summary of Work")
P("KubeQuiz meets every requirement of the problem statement. The quiz application is "
  "containerised in a small, hardened image; it runs on Kubernetes as several stateless replicas "
  "that heal themselves; the whole environment is deployed on a Linux machine by one idempotent "
  "Ansible playbook; and a HorizontalPodAutoscaler adds and removes replicas in response to "
  "simulated students. In the measured run the system scaled from 3 to 7 pods within about 20 "
  "seconds, held CPU at its 50% target, spread the work across all seven pods and returned to 3 "
  "pods afterwards, with zero failed requests across more than 105,000 requests. A four-job CI "
  "pipeline, including an end-to-end test on a temporary cluster, checks every change.")
H3("10.2 Key Outcomes")
table("Table 10.1: How each requirement was met", ["Requirement", "What was built", "Evidence"], [
    ["Docker: quiz application containers", "Multi-stage, non-root 206 MB image with a health check; Docker Compose for development", "Container healthy, uid 10001; 0 failures under 100 users"],
    ["Kubernetes: multiple application replicas", "Deployment of 3\u201310 stateless replicas behind a NodePort Service; shared volume; probes; rolling updates", "3/3 ready; requests answered by 3 distinct pods; deleted pod replaced"],
    ["Ansible: automated deployment", "`site.yml` with six roles, plus `scale-demo.yml` and `teardown.yml`", "Full deployment from a Linux machine with Docker; second run changed=0"],
    ["Extension: horizontal scaling with simulated users", "HPA at 50% CPU; Locust simulated students; automated demonstration playbook", "3 \u2192 7 \u2192 3 pods; all 7 served traffic; CPU held at 50%; 0 failures"],
], [1.7, 2.4, 2.1])
H3("10.3 Learning Experience")
bullets([
    "**Verify each phase before building on the next.** Problems were found where they were "
    "introduced: the CSRF defect while writing the application, the containerd build failure "
    "while moving to Kubernetes, the idempotency defect while automating.",
    "**Static checks are necessary but not sufficient.** All manifests and playbooks passed "
    "validation and linting before the first live run, yet the live run still exposed four "
    "problems (Table 5.8).",
    "**Idempotency has to be designed.** A re-run reports no change only if every task compares "
    "the desired state with the actual state, down to details as small as a timestamp inside an "
    "image.",
    "**Measure before tuning.** The pod CPU request and the simulated users' connection behaviour "
    "were both changed because of measured data, and the autoscaler then behaved as predicted.",
    "**Scaling is about traffic, not just replicas.** Watching requests per pod, not only the "
    "replica count, is what showed that the first scaling run was only half working.",
])
P("Future work follows from the limitations in Table 9.1: PostgreSQL instead of SQLite to allow "
  "several nodes, an Ingress controller for TLS and request-level balancing, Ansible Vault for "
  "secrets, autoscaling on request rate from Prometheus, and GitOps-based continuous deployment.")

# ===================== References ==========================================
chapter("References")
refs = [
    "A. Verma, L. Pedrosa, M. Korupolu, D. Oppenheimer, E. Tune and J. Wilkes, \u201cLarge-scale cluster management at Google with Borg,\u201d in Proc. 10th European Conference on Computer Systems (EuroSys), 2015.",
    "B. Burns, B. Grant, D. Oppenheimer, E. Brewer and J. Wilkes, \u201cBorg, Omega, and Kubernetes,\u201d ACM Queue, vol. 14, no. 1, 2016.",
    "D. Merkel, \u201cDocker: Lightweight Linux containers for consistent development and deployment,\u201d Linux Journal, no. 239, 2014.",
    "T. Lorido-Botran, J. Miguel-Alonso and J. A. Lozano, \u201cA review of auto-scaling techniques for elastic applications in cloud environments,\u201d Journal of Grid Computing, vol. 12, no. 4, 2014.",
    "L. Bass, I. Weber and L. Zhu, DevOps: A Software Architect\u2019s Perspective. Addison-Wesley, 2015.",
    "The Kubernetes Authors, \u201cHorizontal Pod Autoscaling,\u201d Kubernetes Documentation, kubernetes.io.",
    "Red Hat, \u201cAnsible Documentation\u201d and \u201ckubernetes.core collection,\u201d docs.ansible.com.",
    "Docker Inc., \u201cInstall Docker Engine on Ubuntu\u201d and \u201cDockerfile reference,\u201d docs.docker.com.",
    "Locust, \u201cLocust Documentation,\u201d docs.locust.io; Prometheus Authors, \u201cPrometheus Documentation,\u201d prometheus.io.",
    "W. Felter, A. Ferreira, R. Rajamony and J. Rubio, \u201cAn updated performance comparison of virtual machines and Linux containers,\u201d in Proc. IEEE International Symposium on Performance Analysis of Systems and Software (ISPASS), 2015.",
    "K. Morris, Infrastructure as Code: Managing Servers in the Cloud. O\u2019Reilly Media, 2016.",
    "GitHub, \u201cGitHub Actions documentation\u201d and \u201cWorking with the Container registry,\u201d docs.github.com.",
]
for i, r in enumerate(refs, 1):
    p = d.add_paragraph(style="KQ Body")
    p.paragraph_format.left_indent = Inches(0.45)
    p.paragraph_format.first_line_indent = Inches(-0.45)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.add_run(f"[{i}]\t{r}")

d.save(OUT)
print("saved", OUT)
