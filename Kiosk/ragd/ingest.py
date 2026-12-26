"""Turn verified kiosk content into retrievable chunks.

Two sources, both of which a human has already checked:

  1. ``punch-kiosk/src/data/asietContent.js`` -- the kiosk's single source of
     truth, exported to JSON by node (tools/export_content.mjs). Every fact
     the detail panels show, and nothing else.
  2. ``data/sources/*.{md,txt}`` -- optional plain-text files a person has
     read and dropped in deliberately, for things the content module does not
     carry (a saved page from the official site, a printed notice).

**Why there is no web scraper here.** ARCHITECTURE.md section 5 describes the
knowledge base as "asietContent.js + the official site", and it would be easy
to point a crawler at adishankara.ac.in and re-run it nightly. That is
exactly the wrong shape for this deployment: a crawler pulls in whatever the
site says today -- including stale pages, draft notices and figures nobody on
this project has verified -- and a retrieval layer will happily quote all of
it in Punch's voice to a visitor standing in the lobby. asietContent.js's own
header records the discipline this project already chose: "Anything not
publicly verifiable on the site (e.g. live fee figures, placement %) is
deliberately left out rather than guessed." Ingesting the site wholesale
would reverse that decision as a side effect of an infrastructure choice,
which is not the kind of decision that should be made by a cron job. So the
auto-update path (tools/build_index.py, run on a timer) re-reads *reviewed*
sources and rebuilds the index from them; adding a new source is a human act.
If the team later wants a crawler, the honest version has a review queue
between the fetch and the index, and that is a separate piece of work.

Chunking strategy: one chunk per fact, built from the structure that is
already in the data, rather than a sliding window over concatenated prose.
The content module is structured (a contact block, a programme list, a
faculty roster per department), so a window would cut a phone number away
from the label that says what it is for. Structure-aware chunks also let
every chunk carry a real citation (chunks.py) instead of "page 3".
"""

import json
import os
import subprocess

from chunks import (
    Chunk, split_long,
    KIND_ACCREDITATION, KIND_ADMISSION, KIND_CLUB, KIND_CONTACT,
    KIND_DEPARTMENT, KIND_DOCUMENT, KIND_EVENT, KIND_FACILITY,
    KIND_FACULTY, KIND_INSTITUTION, KIND_PROGRAM,
)

CONTENT_SOURCE = "asietContent.js"


class IngestError(RuntimeError):
    pass


# --------------------------------------------------------------------------
# Source 1: the kiosk content module, via node
# --------------------------------------------------------------------------

def export_content_json(content_js_path, node="node"):
    """Run tools/export_content.mjs and return the parsed exports.

    Raises IngestError with node's own stderr on failure rather than
    returning a partial dict -- a half-ingested corpus is worse than no
    corpus, because it fails as a wrong answer instead of a refusal.
    """
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "tools", "export_content.mjs")
    if not os.path.exists(content_js_path):
        raise IngestError(f"content module not found: {content_js_path}")
    try:
        proc = subprocess.run(
            [node, script, os.path.abspath(content_js_path)],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
    except FileNotFoundError:
        raise IngestError(
            f"`{node}` not found. ingest.py shells out to node to import the "
            f"kiosk's ES module (see tools/export_content.mjs for why). "
            f"Install Node 18+ or point RAG_NODE at a binary."
        )
    except subprocess.TimeoutExpired:
        raise IngestError("node timed out importing the content module")
    if proc.returncode != 0:
        raise IngestError(f"node failed: {proc.stderr.strip()}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise IngestError(f"could not parse node output as JSON: {exc}")


def _c(text, kind, section, title, max_chars):
    """Build one or more chunks from a fact, splitting only if over-long."""
    return [
        Chunk(text=piece, kind=kind, section=section, source=CONTENT_SOURCE,
              title=title)
        for piece in split_long(text, max_chars)
    ]


def chunks_from_content(data, max_chunk_chars=700):
    """Map the exported content module onto chunks, one handler per export.

    Every handler writes a self-contained sentence: "The Central Library
    offers ..." rather than "Reference & digital sections". A retrieved chunk
    is read by the model with no surrounding context and shown to a visitor
    as a citation, so a bare fragment is both harder to retrieve and useless
    as provenance.
    """
    out = []
    add = out.extend

    inst = data.get("institution") or {}
    if inst:
        landmarks = ", ".join(inst.get("landmarks") or [])
        founded = inst.get("establishedDate") or inst.get("founded", "")
        # One fact per chunk. In a single long chunk the founding date and the
        # airport distance scored too low to be found at all.
        short = inst.get("shortName", "ASIET")
        facts = [f"{inst.get('name', '')} ({short}) is located at "
                 f"{inst.get('address', '')}.",
                 f"{short} was founded (established) on {founded}."]
        if landmarks:
            facts.append(f"Distance to {short}: it is {landmarks}.")
        facts.append(f"The official website of {short} is {inst.get('website', '')}.")
        for i, fact in enumerate(facts):
            add(_c(fact, KIND_INSTITUTION, f"institution[{i}]" if i else "institution",
                   "About ASIET", max_chunk_chars))
        if inst.get("tagline"):
            add(_c(f"{inst.get('shortName', 'ASIET')} is {inst['tagline']}.",
                   KIND_INSTITUTION, "institution.tagline", "About ASIET",
                   max_chunk_chars))
        meta_parts = []
        if inst.get("trust"):
            meta_parts.append(f"Managed by {inst['trust']}.")
        if inst.get("affiliation"):
            meta_parts.append(f"Affiliation: {inst['affiliation']}.")
        if inst.get("workingHours"):
            meta_parts.append(f"Working hours: {inst['workingHours']}.")
        if meta_parts:
            add(_c(f"{inst.get('shortName', 'ASIET')} institutional overview: " + " ".join(meta_parts),
                   KIND_INSTITUTION, "institution.overview", "About ASIET", max_chunk_chars))
        if inst.get("vision"):
            add(_c(f"Vision of ASIET: {inst['vision']}",
                   KIND_INSTITUTION, "institution.vision", "ASIET Vision", max_chunk_chars))
        if inst.get("mission"):
            mission_txt = " ".join(inst["mission"]) if isinstance(inst["mission"], list) else str(inst["mission"])
            add(_c(f"Mission of ASIET: {mission_txt}",
                   KIND_INSTITUTION, "institution.mission", "ASIET Mission", max_chunk_chars))
        if inst.get("sisterInstitutions"):
            add(_c("ASIET sister institutions under Adi Shankara Trust include: "
                   + ", ".join(inst["sisterInstitutions"]) + ".",
                   KIND_INSTITUTION, "institution.sisterInstitutions",
                   "Sister Institutions", max_chunk_chars))

    for acc in data.get("accreditations") or []:
        label = acc.get("label", "")
        detail = acc.get("detail", "")
        add(_c(f"ASIET accreditation and recognition: {label}."
               f"{(' ' + detail + '.') if detail else ''}",
               KIND_ACCREDITATION, "accreditations", "Accreditations",
               max_chunk_chars))

    for person in data.get("leadership") or []:
        phone = person.get("phone")
        add(_c(f"{person.get('name', '')} is the {person.get('role', '')} of ASIET."
               f"{(' Phone: ' + phone + '.') if phone else ''}",
               KIND_CONTACT, "leadership", "College leadership", max_chunk_chars))

    contact = data.get("contact") or {}
    if contact:
        phones = ", ".join(contact.get("phones") or [])
        principal_email = contact.get("principalEmail", "")
        add(_c(f"ASIET general contact numbers: {phones}. "
               f"Email: {contact.get('email', '')}. "
               f"{('Principal email: ' + principal_email + '. ') if principal_email else ''}"
               f"Fax: {contact.get('fax', '')}. "
               f"Admissions portal: {contact.get('admissionsPortal', '')}.",
               KIND_CONTACT, "contact", "Contact numbers", max_chunk_chars))
        for line in contact.get("lines") or []:
            add(_c(f"ASIET {line.get('label', '')} phone number: "
                   f"{line.get('value', '')}.",
                   KIND_CONTACT, "contact.lines",
                   f"Contact — {line.get('label', '')}", max_chunk_chars))

    for helpline in data.get("helplines") or []:
        add(_c(f"ASIET Helpline — {helpline.get('label', '')}: {helpline.get('value', '')}."
               f"{(' ' + helpline['detail']) if helpline.get('detail') else ''}",
               KIND_CONTACT, "helplines", f"Helpline — {helpline.get('label', '')}",
               max_chunk_chars))

    programs = data.get("programs") or {}
    ug = programs.get("ug") or []
    if ug:
        add(_c("ASIET offers B.Tech undergraduate degrees in: "
               + ", ".join(p.get("name", "") for p in ug) + ".",
               KIND_PROGRAM, "programs.ug", "B.Tech programmes", max_chunk_chars))
    pg = programs.get("pg") or []
    if pg:
        add(_c("ASIET offers M.Tech postgraduate degrees in: "
               + ", ".join(p.get("name", "") for p in pg) + ".",
               KIND_PROGRAM, "programs.pg", "M.Tech programmes", max_chunk_chars))
    business = programs.get("business") or []
    if business:
        add(_c("ASIET's business school offers: "
               + ", ".join(p.get("name", "") for p in business) + ".",
               KIND_PROGRAM, "programs.business", "MBA and MCA",
               max_chunk_chars))
    phd = programs.get("phd") or []
    if phd:
        add(_c("ASIET offers PhD research programmes in: " + ", ".join(phd) + ".",
               KIND_PROGRAM, "programs.phd", "PhD programmes", max_chunk_chars))
    for dept_name, meta in (data.get("phdProgramMeta") or {}).items():
        if isinstance(meta, dict):
            parts = [f"{k}: {v}" for k, v in meta.items() if v]
            desc = "; ".join(parts)
        else:
            desc = str(meta)
        if desc:
            add(_c(f"PhD in {dept_name} at ASIET: {desc}.",
                   KIND_PROGRAM, f"phdProgramMeta.{dept_name}",
                   f"PhD — {dept_name}", max_chunk_chars))

    def add_rich_list(items, kind, section, prefix):
        for item in items or []:
            label = item.get("label", "")
            detail = item.get("detail", "")
            summary = item.get("summary", "")
            highlights = item.get("highlights") or []
            body = f"{prefix} — {label}"
            if detail:
                body += f": {detail}."
            if summary:
                body += f" {summary}"
            if highlights:
                body += " Highlights: " + "; ".join(str(h) for h in highlights) + "."
            add(_c(body, kind, f"{section}.{item.get('key', label)}",
                   f"{prefix} — {label}", max_chunk_chars))

    add_rich_list(data.get("facilities"), KIND_FACILITY, "facilities", "Campus facility at ASIET")
    add_rich_list(data.get("innovationCenters"), KIND_FACILITY, "innovationCenters", "ASIET innovation centre")
    add_rich_list(data.get("campusActivities"), KIND_CLUB, "campusActivities", "ASIET campus activity")

    support = data.get("studentSupport") or []
    if support:
        add(_c("ASIET student support bodies and committees: "
               + ", ".join(support) + ".",
               KIND_FACILITY, "studentSupport", "Student support",
               max_chunk_chars))
    add_rich_list(data.get("studentSupportDetails"), KIND_FACILITY, "studentSupportDetails", "ASIET student support")

    grievance = data.get("grievance") or {}
    if grievance:
        committees = "; ".join(
            f"{c.get('name', '')} ({c.get('detail', '')})"
            if isinstance(c, dict) else str(c)
            for c in (grievance.get("committees") or [])
        )
        cats = ", ".join(str(c) for c in (grievance.get("categories") or []))
        add(_c(f"ASIET Student Grievance Redressal Cell (SGRC): chairman {grievance.get('chairman', '')}, "
               f"email {grievance.get('email', '')}, portal {grievance.get('portal', '')}. "
               f"{grievance.get('note', '')} "
               f"{('Categories: ' + cats + '. ') if cats else ''}"
               f"{('Committees: ' + committees + '.') if committees else ''}",
               KIND_CONTACT, "grievance", "Student Grievance Redressal", max_chunk_chars))

    clubs = data.get("clubs") or []
    if clubs:
        add(_c("Student clubs and technical societies at ASIET: "
               + ", ".join(clubs) + ".",
               KIND_CLUB, "clubs", "Student clubs", max_chunk_chars))
    add_rich_list(data.get("clubDetails"), KIND_CLUB, "clubDetails", "ASIET club")

    ieee = data.get("ieee") or {}
    if ieee:
        societies = ", ".join(
            f"{s.get('name', '')} ({s.get('detail', '')})"
            if isinstance(s, dict) else str(s)
            for s in (ieee.get("societies") or [])
        )
        hl = "; ".join(str(h) for h in (ieee.get("highlights") or []))
        add(_c(f"{ieee.get('label', 'IEEE Student Branch ASIET')}: {ieee.get('detail', '')}. "
               f"Branch Counselor: {ieee.get('counselor', '')}. Website: {ieee.get('website', '')}. "
               f"{ieee.get('summary', '')}",
               KIND_CLUB, "ieee.overview", "IEEE Student Branch ASIET", max_chunk_chars))
        if societies:
            add(_c(f"IEEE ASIET technical societies and chapters: {societies}.",
                   KIND_CLUB, "ieee.societies", "IEEE Societies", max_chunk_chars))
        if hl:
            add(_c(f"IEEE Student Branch ASIET highlights and awards: {hl}.",
                   KIND_CLUB, "ieee.highlights", "IEEE Awards & Highlights", max_chunk_chars))

    social = data.get("socialService") or []
    if social:
        add(_c("Social service and outreach initiatives at ASIET: "
               + ", ".join(social) + ".",
               KIND_CLUB, "socialService", "Social service", max_chunk_chars))
    add_rich_list(data.get("socialServiceDetails"), KIND_CLUB, "socialServiceDetails", "ASIET social service")

    adm = data.get("admissions") or {}
    if adm:
        fee_pg = adm.get("applicationFeePG", "")
        add(_c(f"ASIET admissions portal: {adm.get('portal', '')}."
               f"{(' PG application fee: ' + str(fee_pg) + '.') if fee_pg else ''}",
               KIND_ADMISSION, "admissions.portal", "Admissions portal",
               max_chunk_chars))
        for i, note in enumerate(adm.get("notes") or []):
            add(_c(f"ASIET admissions: {note}",
                   KIND_ADMISSION, f"admissions.notes[{i}]", "Admissions",
                   max_chunk_chars))
        # One chunk per programme: joined together they are too long to fit,
        # and a question is about one programme at a time.
        for i, e in enumerate(adm.get("eligibility") or []):
            if isinstance(e, dict) and e.get("detail"):
                add(_c(f"ASIET admission eligibility for {e.get('program', '')}: "
                       f"{e['detail']}", KIND_ADMISSION,
                       f"admissions.eligibility[{i}]",
                       f"Admissions eligibility — {e.get('program', '')}",
                       max_chunk_chars))
        schol = adm.get("scholarships") or []
        if schol:
            schol_txt = "; ".join(
                f"{s.get('name', '')}: {s.get('detail', '')}"
                if isinstance(s, dict) else str(s)
                for s in schol
            )
            add(_c(f"ASIET scholarships and fee waivers: {schol_txt}.",
                   KIND_ADMISSION, "admissions.scholarships", "Scholarships",
                   max_chunk_chars))

    plc = data.get("placement") or {}
    if plc:
        alts = ", ".join(plc.get("alternateEmails") or [])
        add(_c(f"ASIET Placements & Training Cell: Dean {plc.get('dean', '')}, "
               f"Coordinator {plc.get('coordinator', '')}. Phone: {plc.get('phone', '')}, "
               f"Mobile: {plc.get('mobile', '')}, Email: {plc.get('email', '')}"
               f"{(', alternate emails: ' + alts) if alts else ''}.",
               KIND_CONTACT, "placement.contact", "Placements & Training Cell",
               max_chunk_chars))
        if plc.get("overview") or plc.get("highlights"):
            hl = "; ".join(str(h) for h in (plc.get("highlights") or []))
            add(_c(f"ASIET Training & Placement overview: {plc.get('overview', '')} "
                   f"{('Highlights: ' + hl + '.') if hl else ''}",
                   KIND_INSTITUTION, "placement.overview", "Placements overview",
                   max_chunk_chars))
        if plc.get("drives"):
            companies = "; ".join(str(d.get("company", "")) for d in plc["drives"])
            add(_c(f"ASIET campus placement drives & recruiters: {companies}.",
                   KIND_EVENT, "placement.drives", "Campus placement drives",
                   max_chunk_chars))
            # The date is in the text so that a past drive cannot pass for an
            # upcoming one.
            for i, d in enumerate(plc["drives"]):
                add(_c(f"ASIET placement drive by {d.get('company', '')} on "
                       f"{d.get('date', '')}, for {d.get('eligible', '')}.",
                       KIND_EVENT, f"placement.drive[{i}]",
                       f"Placement drive — {d.get('company', '')}",
                       max_chunk_chars))
        team = plc.get("team") or []
        if team:
            add(_c("ASIET placement team: " + "; ".join(
                       f"{t.get('name', '')}, {t.get('role', '')}" for t in team) + ".",
                   KIND_CONTACT, "placement.team", "Placement team",
                   max_chunk_chars))

    for fest in data.get("campusFests") or []:
        add(_c(f"ASIET campus fest — {fest.get('name', '')}: {fest.get('detail', '')}.",
               KIND_EVENT, f"campusFests.{fest.get('name', '')}",
               f"Campus Fest — {fest.get('name', '')}", max_chunk_chars))

    # `events` mixes upcoming events and recent news (see the content module's
    # own comment). Both are indexed with their date IN the text, so a model
    # cannot present a past item as upcoming without the date being visible in
    # the retrieved context -- and answer.py can be asked to check it.
    # "college event" / "college news" rather than bare "event": a lexical
    # retriever can only match words that are present, and a visitor asks
    # "what's the next college event?" -- which otherwise matches the chunk
    # titled "College leadership" and nothing else.
    for ev in data.get("events") or []:
        kind_label = ("college event" if ev.get("kind") == "event"
                      else "college news")
        location = ev.get("location", "")
        add(_c(f"ASIET {kind_label} — {ev.get('title', '')} "
               f"({ev.get('dateLabel', ev.get('date', ''))}): {ev.get('sub', '')}."
               f"{(' Location: ' + location + '.') if location else ''}",
               KIND_EVENT, f"events[{ev.get('id', '')}]",
               f"{ev.get('title', '')}", max_chunk_chars))

    for dept in data.get("facultyDirectory") or []:
        key = dept.get("key", "")
        name = dept.get("name", "")
        members = dept.get("members") or []
        # "HOD" is spelled out in the text because it is the term visitors and
        # the kiosk itself use -- chatEngine.js matches on \bhod\b, and the
        # panels are labelled that way. A lexical retriever cannot match an
        # abbreviation that appears nowhere in the corpus, and "Who is the HOD
        # of CSE?" is one of the four questions printed on the home screen.
        add(_c(f"{dept.get('hod', '')} is the Head of Department (HOD) of the "
               f"{name} department ({key}) at ASIET. The department has "
               f"{len(members)} faculty members.",
               KIND_DEPARTMENT, f"facultyDirectory[{key}].hod",
               f"{name} — Head of Department", max_chunk_chars))
        # Faculty rosters are chunked in small groups: one chunk per member is
        # hundreds of near-identical vectors that crowd out everything else at
        # retrieval time, and one chunk per department is far over the context
        # budget for a big department.
        group, n = [], 0
        for m in members:
            group.append(f"{m.get('name', '')} ({m.get('designation', '')})")
            if len(group) == 6:
                n += 1
                add(_c(f"Faculty members in the {name} department ({key}) at "
                       f"ASIET include: " + "; ".join(group) + ".",
                       KIND_FACULTY, f"facultyDirectory[{key}].members[{n}]",
                       f"{name} — faculty", max_chunk_chars))
                group = []
        if group:
            n += 1
            add(_c(f"Faculty members in the {name} department ({key}) at "
                   f"ASIET include: " + "; ".join(group) + ".",
                   KIND_FACULTY, f"facultyDirectory[{key}].members[{n}]",
                   f"{name} — faculty", max_chunk_chars))

    for key, det in (data.get("departmentDetails") or {}).items():
        add(_chunks_from_department_detail(key, det, max_chunk_chars))
    return out


def _chunks_from_department_detail(key, det, max_chars):
    """departmentDetails carries the deep profile across all ASIET departments.
    Each sub-section becomes its own chunk: a visitor asking about labs
    should not have to out-rank the department's vision statement."""
    out = []
    title = f"{key} department"

    def add(text, section, kind=KIND_DEPARTMENT):
        out.extend(_c(text, kind, f"departmentDetails.{key}.{section}",
                      title, max_chars))

    if det.get("established"):
        add(f"The {key} department at ASIET was established in "
            f"{det['established']}.", "established")
    if det.get("vision"):
        add(f"Vision of the {key} department at ASIET: {det['vision']}", "vision")
    if det.get("mission"):
        add(f"Mission of the {key} department at ASIET: "
            + " ".join(det["mission"]), "mission")
    for p in det.get("programs") or []:
        # Ph.D. and some other programmes publish no intake figure.
        intake = p.get("intake")
        tail = f" with an annual intake of {intake} students" if intake else ""
        add(f"The {key} department at ASIET offers {p.get('name', '')}{tail}.",
            "programs", KIND_PROGRAM)
    for c in det.get("coordinators") or []:
        add(f"{c.get('name', '')} is the {c.get('role', '')} of the {key} "
            f"department at ASIET.", "coordinators", KIND_CONTACT)
    labs = det.get("labs") or []
    if labs:
        add(f"Laboratories in the {key} department at ASIET: "
            + ", ".join(f"{l.get('name', '')} ({l.get('focus', '')})" for l in labs)
            + ".", "labs", KIND_FACILITY)
    research = det.get("research") or {}
    if research:
        add(f"Research output of the {key} department at ASIET: "
            f"{research.get('patents', 0)} patents, "
            f"{research.get('journalPublications', 0)} journal publications, "
            f"{research.get('conferencePublications', 0)} conference "
            f"publications and {research.get('books', 0)} books.", "research")
        for proj in research.get("fundedProjects") or []:
            add(f"Funded research project in the {key} department at ASIET: "
                f"\"{proj.get('title', '')}\", funded by "
                f"{proj.get('funder', '')} for {proj.get('amount', '')} "
                f"({proj.get('year', '')}, {proj.get('duration', '')}).",
                "research.fundedProjects")
    if det.get("collaborations"):
        add(f"Industry and academic collaborations of the {key} department at "
            f"ASIET: " + ", ".join(det["collaborations"]) + ".", "collaborations")
    if det.get("clubs"):
        add(f"Clubs and societies in the {key} department at ASIET: "
            + ", ".join(det["clubs"]) + ".", "clubs", KIND_CLUB)
    if det.get("addOnPrograms"):
        add(f"Add-on and value-added programmes offered by the {key} "
            f"department at ASIET: " + ", ".join(det["addOnPrograms"]) + ".",
            "addOnPrograms", KIND_PROGRAM)
    projects = det.get("studentProjects") or []
    if projects:
        add(f"Student projects from the {key} department at ASIET: "
            + "; ".join(f"{p.get('name', '')} — {p.get('detail', '')}"
                        for p in projects) + ".", "studentProjects")
    if det.get("achievements"):
        add(f"Achievements of the {key} department at ASIET: "
            + " ".join(det["achievements"]), "achievements")
    if det.get("signatureEvents"):
        add(f"Signature events of the {key} department at ASIET: "
            + "; ".join(det["signatureEvents"]) + ".", "signatureEvents",
            KIND_EVENT)
    return out


# --------------------------------------------------------------------------
# Source 2: reviewed plain-text documents
# --------------------------------------------------------------------------

def chunks_from_sources_dir(sources_dir, max_chunk_chars=700):
    """Chunk every .md/.txt file in sources_dir on blank lines.

    Paragraph splitting (not a fixed window) because these are documents a
    person wrote or saved: a paragraph is already the author's own unit of one
    idea. Markdown headings become the chunk title so the citation shown to a
    visitor says "Hostel fees (hostel-notice.md)" rather than a line number.
    """
    out = []
    if not sources_dir or not os.path.isdir(sources_dir):
        return out
    for name in sorted(os.listdir(sources_dir)):
        if not name.lower().endswith((".md", ".txt")):
            continue
        # README.md documents the folder for the team; it is not content about
        # the college, and indexing it would let a visitor's question retrieve
        # this project's own instructions. Same for anything underscored.
        if name.lower() == "readme.md" or name.startswith("_"):
            continue
        path = os.path.join(sources_dir, name)
        try:
            with open(path, encoding="utf-8") as fh:
                raw = fh.read()
        except OSError:
            continue
        heading = ""
        para, paras = [], []
        for line in raw.splitlines():
            stripped = line.strip()
            # One-line HTML comments record where a file came from; they are
            # for reviewers, not for visitors.
            if stripped.startswith("<!--") and stripped.endswith("-->"):
                continue
            if stripped.startswith("#"):
                if para:
                    paras.append((heading, " ".join(para)))
                    para = []
                heading = stripped.lstrip("#").strip()
                continue
            if not stripped:
                if para:
                    paras.append((heading, " ".join(para)))
                    para = []
                continue
            para.append(stripped)
        if para:
            paras.append((heading, " ".join(para)))
        for i, (head, text) in enumerate(paras):
            for piece in split_long(text, max_chunk_chars):
                out.append(Chunk(
                    text=piece, kind=KIND_DOCUMENT,
                    section=f"{name}#{i}", source=name,
                    title=head or os.path.splitext(name)[0],
                ))
    return out


def build_corpus(config, node=None):
    """Everything: content module + reviewed documents, in that order."""
    node = node or os.environ.get("RAG_NODE", "node")
    data = export_content_json(config.content_js, node=node)
    corpus = chunks_from_content(data, config.max_chunk_chars)
    corpus += chunks_from_sources_dir(config.sources_dir, config.max_chunk_chars)
    return corpus
